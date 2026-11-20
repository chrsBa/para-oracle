import asyncio
import json
from collections import Counter
from datetime import date, time

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from para_oracle.settings import load_settings
from para_oracle.trackval import igc, xcontest
from para_oracle.trackval.compare import score_day, score_run, spearman
from para_oracle.trackval.matching import match_by_name, match_flight
from para_oracle.trackval.compare import fit_hours
from para_oracle.trackval.schema import Flight, ProposalRun, SiteProposal, ToolProposal
from para_oracle.trackval.sites import Launch, clean_launch_name, load_launches
from para_oracle.trackval.snapshot import Query, run_snapshot
from para_oracle.trackval.store import log_proposal_run, read_flights, read_proposal_runs, save_flights

LAUNCHES = {
    "pilatus/pilatus-kulm": Launch("pilatus/pilatus-kulm", "Pilatus Kulm", "Pilatus", 46.9793, 8.2552),
    "pilatus/klimsen-west": Launch("pilatus/klimsen-west", "Klimsen West", "Pilatus", 46.9720, 8.2620),
    "rigi/rigi-kulm": Launch("rigi/rigi-kulm", "Rigi Kulm", "Rigi", 47.0565, 8.4850),
    "rigi/seebodenalp": Launch("rigi/seebodenalp", "Seebodenalp", "Rigi", 47.0610, 8.4560),
}


def run_with(proposals: list[SiteProposal], tool: list[ToolProposal] = ()) -> ProposalRun:
    return ProposalRun(
        run_id="r1",
        created_at="2026-11-20T17:00:00Z",
        target_date=date(2026, 11, 21),
        query_id="q",
        query_text="?",
        candidates=sorted(LAUNCHES),
        model="test",
        effort="low",
        prompt="v0",
        tool_called=True,
        tool_proposed=list(tool),
        proposals=proposals,
        summary="",
    )


def flight(site_id: str | None, hhmm: str = "11:00", n: int = 0) -> Flight:
    return Flight(
        flight_id=f"{site_id}-{hhmm}-{n}",
        source="xcontest-saved",
        date=date(2026, 11, 21),
        takeoff_time=time.fromisoformat(hhmm),
        site_id=site_id,
    )


def test_clean_launch_name():
    assert clean_launch_name("1 Pilatus Kulm, 2059 m") == "Pilatus Kulm"
    assert clean_launch_name("1.2 Gendusas oben (Sommer)") == "Gendusas oben (Sommer)"
    assert clean_launch_name("1 Nord / 1474 m ü. M.") == "Nord"
    assert clean_launch_name("1 Jaman (1758m)") == "Jaman"
    assert clean_launch_name("SP2 Süd Sommer und Winter") == "Süd Sommer und Winter"


def test_launches_use_the_agents_site_ids():
    launches = load_launches()
    assert launches["pilatus/1-pilatus-kulm-2059-m"].name == "Pilatus Kulm"
    assert any(lid.startswith("hikeandfly/") for lid in launches)


FIND_RESULT = {
    "result_id": "abc",
    "date": "2026-11-21",
    "proposed": [{"site_id": "pilatus/pilatus-kulm", "hours_that_fit": ["10:00-13:00"]}],
    "not_proposed": [{"site_id": "rigi/rigi-kulm"}],
}


def test_snapshot_logs_tool_and_agent_layers(tmp_path):
    agent = Agent(tools=[])

    @agent.tool_plain
    def find_launch_sites(date: str) -> dict:
        return FIND_RESULT

    answer = {
        "proposals": [
            {"site_id": "pilatus/pilatus-kulm", "rating": "recommended", "rank": 1, "window_start": "11:00",
             "window_end": "15:00", "reason": "test"},
            {"site_id": "made/up", "rating": "recommended", "rank": 2, "reason": "test"},
        ],
        "summary": "test",
    }
    model = TestModel(call_tools=["find_launch_sites"], custom_output_args=answer)
    query = Query(id="q", text="Where can we fly on {date}?")
    run = asyncio.run(run_snapshot(agent, load_settings(), query, date(2026, 11, 21), model))
    assert run.query_text == "Where can we fly on Saturday, 2026-11-21?"
    assert run.tool_called and run.candidates == ["pilatus/pilatus-kulm", "rigi/rigi-kulm"]
    assert run.tool_proposed == [ToolProposal(site_id="pilatus/pilatus-kulm", hours_that_fit=["10:00-13:00"])]
    assert [p.site_id for p in run.proposals] == ["pilatus/pilatus-kulm"]
    assert run.dropped_site_ids == ["made/up"]
    log_proposal_run(run, tmp_path)
    assert read_proposal_runs(date(2026, 11, 21), tmp_path)[0].run_id == run.run_id


SAVED_PAGE = """
<table class="flights wide">
<thead><tr><th>#</th><th>start</th><th>pilot</th><th>launch</th><th>km</th></tr></thead>
<tbody>
<tr><td>1</td><td><div class="full">21.11.26 <em>11:23</em><span class="XCutcOffset">UTC+01:00</span></div></td>
<td><a class="plt" href="#">Jane Pilot</a></td>
<td><div class="full"><span class="cic flag_ch">CH</span><a class="lau" href="#">Pilatus Kulm</a></div></td>
<td class="km"><strong>12.30</strong> km</td><td><div class="cat-B" title="EN B"></div></td></tr>
<tr><td>2</td><td><div class="full">21.11.26 <em>10:05</em><span class="XCutcOffset">UTC+00:00</span></div></td>
<td><a class="plt" href="#">John Pilot</a></td>
<td><div class="full"><a class="lau" href="#">Rigi</a></div></td>
<td class="km"><strong>3.10</strong> km</td><td></td></tr>
<tr><td colspan="6">next page</td></tr>
</tbody></table>
"""


def test_parse_saved_xcontest_page():
    flights = xcontest.parse_saved_page(SAVED_PAGE)
    assert [(f.launch_name, f.takeoff_time, f.distance_km) for f in flights] == [
        ("Pilatus Kulm", time(11, 23), 12.3),
        ("Rigi", time(11, 5), 3.1),  # UTC+00:00 shown, converted to Swiss time
    ]
    assert flights[0].glider_class == "cat-B"
    assert "Jane" not in flights[0].model_dump_json()


def test_parse_csv(tmp_path):
    path = tmp_path / "day.csv"
    path.write_text("date,time,launch,km\n2026-11-21,11:00,Pilatus Kulm,4.2\n", encoding="utf-8")
    [f] = xcontest.parse_csv(path)
    assert (f.date, f.takeoff_time, f.launch_name, f.distance_km) == (date(2026, 11, 21), time(11, 0), "Pilatus Kulm", 4.2)


def igc_text() -> str:
    """Ten minutes standing at Pilatus Kulm, then gliding east at ~10 m/s for ten minutes, one fix per 10 s."""
    lines = ["AXXX", "HFDTEDATE:211126,01"]
    lat, lon = 46.9793, 8.2552
    for i in range(120):
        if i >= 60:
            lon += 10 * 10 / (111_320 * 0.683)
        s = 10 * 60 * 60 + i * 10  # from 10:00:00 UTC
        lat_m, lon_m = round((lat % 1) * 60000), round((lon % 1) * 60000)
        lines.append(f"B{s // 3600:02d}{s // 60 % 60:02d}{s % 60:02d}{int(lat):02d}{lat_m:05d}N{int(lon):03d}{lon_m:05d}EA0205902059")
    return "\n".join(lines)


def test_igc_takeoff_and_match():
    f = igc.parse_igc(igc_text(), "pilot.igc")
    assert f.date == date(2026, 11, 21)
    # Gliding starts 10:10 UTC; the 30 s look-ahead window first averages 5 m/s at 10:09:40 (11:09 Swiss time).
    assert f.takeoff_time == time(11, 9)
    assert 9 <= f.duration_min <= 11
    assert match_flight(f, LAUNCHES, {}).site_id == "pilatus/pilatus-kulm"


def test_match_by_name_and_alias():
    assert match_by_name("Pilatus Kulm", LAUNCHES) == "pilatus/pilatus-kulm"
    assert match_by_name("Pilatus", LAUNCHES) is None  # three Pilatus launches would fit; left to the alias table
    assert match_by_name("Seebodenalp", LAUNCHES) == "rigi/seebodenalp"
    f = Flight(flight_id="x", source="xcontest-saved", date=date(2026, 11, 21), launch_name="Rigi")
    assert match_flight(f, LAUNCHES, {"rigi": "rigi/rigi-kulm"}).match == "alias"


def test_score_run_against_flights_and_baseline():
    run = run_with([
        SiteProposal(site_id="pilatus/pilatus-kulm", rating="recommended", rank=1,
                     window_start=time(10), window_end=time(14), reason=""),
        SiteProposal(site_id="rigi/rigi-kulm", rating="recommended", rank=2, reason=""),
        SiteProposal(site_id="rigi/seebodenalp", rating="not_recommended", reason=""),
        SiteProposal(site_id="pilatus/klimsen-west", rating="insufficient_data", reason=""),
    ], tool=[ToolProposal(site_id="pilatus/pilatus-kulm", hours_that_fit=["10:00-14:00"])])
    flights = [flight("pilatus/pilatus-kulm", "11:00", i) for i in range(3)]
    flights += [flight("pilatus/pilatus-kulm", "15:30"), flight("rigi/seebodenalp"), flight(None)]
    history = Counter({"rigi/seebodenalp": 9, "rigi/rigi-kulm": 2})
    s = score_run(run, flights, history)
    assert s.scored and s.abstained == 1
    assert s.flown == ["pilatus/pilatus-kulm", "rigi/seebodenalp"]
    assert s.precision == 0.5 and s.recall == 0.5 and s.hit_at_1 == 1.0
    assert s.window_coverage == 0.75
    assert s.not_recommended_but_flown == {"rigi/seebodenalp": 1}
    assert s.tool_precision == 1.0 and s.tool_recall == 0.5
    assert s.tool_window_coverage == 0.75  # the 15:30 takeoff is after the tool's last fitting hour
    assert s.flown_but_not_tool_proposed == {"rigi/seebodenalp": 1}
    assert s.baseline_recommended == ["rigi/seebodenalp", "rigi/rigi-kulm"]
    assert s.baseline_precision == 0.5


def test_run_without_tool_call_is_not_scored():
    run = run_with([]).model_copy(update={"tool_called": False})
    assert score_run(run, [flight("rigi/rigi-kulm")], Counter()).reason_unscored == "the agent did not call find_launch_sites"


def test_fit_hours():
    assert fit_hours(["10:00-12:00", "15:00"]) == {10, 11, 12, 15}


def test_day_without_flights_is_not_scored(tmp_path):
    run = run_with([SiteProposal(site_id="rigi/rigi-kulm", rating="recommended", rank=1, reason="")])
    log_proposal_run(run, tmp_path)
    [s] = score_day(date(2026, 11, 21), tmp_path)
    assert not s.scored and s.reason_unscored == "no observations that day"


def test_save_flights_replaces_by_id(tmp_path):
    save_flights([flight("rigi/rigi-kulm")], tmp_path)
    save_flights([flight("rigi/rigi-kulm").model_copy(update={"distance_km": 5.0})], tmp_path)
    [f] = read_flights(date(2026, 11, 21), tmp_path)
    assert f.distance_km == 5.0


def test_spearman():
    assert spearman([1, 2, 3], [10, 20, 30]) == 1.0
    assert spearman([3, 3, 3], [1, 2, 3]) is None


def test_marginal_launches_count_as_suggested_in_listed_order():
    run = run_with([
        SiteProposal(site_id="rigi/seebodenalp", rating="marginal", reason=""),
        SiteProposal(site_id="rigi/rigi-kulm", rating="marginal", reason=""),
        SiteProposal(site_id="pilatus/pilatus-kulm", rating="recommended", reason=""),
    ])
    s = score_run(run, [flight("rigi/rigi-kulm")], Counter())
    assert s.recommended == ["pilatus/pilatus-kulm", "rigi/seebodenalp", "rigi/rigi-kulm"]
    assert s.precision == round(1 / 3, 3) and s.hit_at_1 == 0.0
