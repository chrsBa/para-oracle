"""The pilot's plan as AG-UI state, and the `propose_plan_change` tool."""

import asyncio
from types import SimpleNamespace

from para_oracle.launch_sites import LaunchSite
from para_oracle.plan import ChatState, PlanDeps, TripPlanState, describe_plan, plan_of
from para_oracle.tools.launch_sites import launch_sites_tools
from para_oracle.tools.plan import plan_tools

from test_launch_sites import landing, location, make_store, site


def ctx(plan: dict | None = None) -> SimpleNamespace:
    """A stand-in for RunContext: only `deps` is read."""
    return SimpleNamespace(deps=PlanDeps(ChatState.model_validate({"trip_plan": plan} if plan else {})))


def test_an_empty_plan_says_so():
    assert describe_plan(TripPlanState()) == "The pilot's plan is empty: nothing is decided yet."
    assert plan_of(None) == TripPlanState()


def test_the_plan_is_described_for_the_prompt():
    plan = TripPlanState.model_validate(
        {
            "day": {"date": "2026-11-22"},
            "launch": {
                "result_id": "abc",
                "site_id": "x/niederhorn",
                "name": "Niederhorn",
                "kind": "launch_site",
                "latitude": 46.71,
                "longitude": 7.77,
                "altitude_m": 1950,
                "date": "2026-11-22",
                "fit": "fits 10:00-14:00, up to 22 km/h",
            },
            "checklist": [{"text": "Check the DABS", "done": True}, {"text": "Webcams"}],
        }
    )
    text = describe_plan(plan)
    assert "- Day: 2026-11-22" in text
    assert "Niederhorn (SHV/FSVL launch site; result_id abc, site_id x/niederhorn; 46.71000, 7.77000, 1950 m)" in text
    assert "fits 10:00-14:00" in text
    assert "Checklist (1 of 2 done): [x] Check the DABS; [ ] Webcams" in text
    assert "never by itself" in text


def test_a_broken_plan_from_the_client_is_dropped():
    assert ChatState.model_validate({"trip_plan": {"launch": {"name": 3}}}).trip_plan is None
    assert ChatState.model_validate({"trip_plan": {"day": {"date": "x" * 500}}}).trip_plan is None
    # Unknown fields are ignored, not an error.
    state = ChatState.model_validate({"trip_plan": {"day": {"date": "2026-11-22", "colour": "red"}}, "other": 1})
    assert state.trip_plan.day.date == "2026-11-22"


def stored(tmp_path, which=0):
    good = LaunchSite(**{**site("Good").__dict__, "landings": (landing("A Near"), landing("B Bad", None, None, None, "no coordinates"))})
    store, _ = make_store(tmp_path, [good, site("Other")], {"test/good": location(12, 180, 20), "test/other": location(12, 180, 20)})
    find = launch_sites_tools(store)[0]
    result_id = asyncio.run(find(date="2026-11-05")).return_value["result_id"]
    return plan_tools(store)[which], result_id


def test_propose_a_launch(tmp_path):
    propose, result_id = stored(tmp_path)
    answer = asyncio.run(propose(ctx(), change="launch", result_id=result_id, site_id="test/good"))
    assert answer["proposal"] == {"change": "launch", "result_id": result_id, "site_id": "test/good", "name": "Good", "date": "2026-11-05"}
    assert answer["card_in_chat"] is True and "never say it was added" in answer["note"]
    assert "error" in asyncio.run(propose(ctx(), change="launch", result_id=result_id, site_id="test/nope"))
    assert "error" in asyncio.run(propose(ctx(), change="launch"))


def test_replacing_the_launch_says_what_goes(tmp_path):
    propose, result_id = stored(tmp_path)
    plan = {
        "launch": {"result_id": result_id, "site_id": "test/good", "name": "Good", "date": "2026-11-05"},
        "landing": {"name": "A Near"},
    }
    again = asyncio.run(propose(ctx(plan), change="launch", result_id=result_id, site_id="test/good"))
    assert "already the plan's launch" in again["error"]
    other = asyncio.run(propose(ctx(plan), change="launch", result_id=result_id, site_id="test/other"))
    assert other["proposal"]["replaces"] == "Good"
    assert other["proposal"]["also_removes"] == ["landing"]


def test_propose_a_landing_of_the_plans_launch(tmp_path):
    propose, result_id = stored(tmp_path)
    assert "no launch yet" in asyncio.run(propose(ctx(), change="landing", landing_name="A Near"))["error"]
    plan = {"launch": {"result_id": result_id, "site_id": "test/good", "name": "Good"}}
    answer = asyncio.run(propose(ctx(plan), change="landing", landing_name="A Near"))
    assert answer["proposal"] == {"change": "landing", "result_id": result_id, "site_id": "test/good", "name": "A Near"}
    unknown = asyncio.run(propose(ctx(plan), change="landing", landing_name="Z"))["error"]
    assert "A Near, B Bad" in unknown
    assert "coordinates" in asyncio.run(propose(ctx(plan), change="landing", landing_name="B Bad"))["error"]
    elsewhere = asyncio.run(propose(ctx(plan), change="landing", result_id=result_id, site_id="test/other", landing_name="A"))
    assert "not the plan's launch" in elsewhere["error"]


def test_propose_a_route_a_day_and_checks(tmp_path):
    propose, _ = stored(tmp_path)
    assert asyncio.run(propose(ctx(), change="route", route_id="0a1b2c3d"))["proposal"] == {"change": "route", "route_id": "0a1b2c3d"}
    assert "error" in asyncio.run(propose(ctx(), change="route", route_id="x"))
    assert asyncio.run(propose(ctx(), change="day", date="2026-11-22"))["proposal"] == {"change": "day", "date": "2026-11-22"}
    same = asyncio.run(propose(ctx({"day": {"date": "2026-11-22"}}), change="day", date="2026-11-22"))
    assert "already" in same["error"]
    checks = asyncio.run(propose(ctx(), change="checklist", items=["  Check  the DABS ", "", "Webcams"]))
    assert checks["proposal"] == {"change": "checklist", "items": ["Check the DABS", "Webcams"]}
    assert "error" in asyncio.run(propose(ctx(), change="checklist", items=["x"] * 6))


def test_add_to_plan_applies_in_the_browser_with_an_id(tmp_path):
    add, result_id = stored(tmp_path, which=1)
    assert add.__name__ == "add_to_plan"
    first = asyncio.run(add(ctx(), change="launch", result_id=result_id, site_id="test/good"))
    assert first["applied"] == {"change": "launch", "result_id": result_id, "site_id": "test/good", "name": "Good", "date": "2026-11-05"}
    assert first["card_in_chat"] is True and "Undo" in first["note"]
    second = asyncio.run(add(ctx(), change="launch", result_id=result_id, site_id="test/good"))
    assert len(first["change_id"]) == 12 and first["change_id"] != second["change_id"]
    # The same checks as a proposal.
    plan = {"launch": {"result_id": result_id, "site_id": "test/good", "name": "Good", "date": "2026-11-05"}}
    assert asyncio.run(add(ctx(plan), change="launch", result_id=result_id, site_id="test/good"))["error"].startswith("Not added:")
    replace = asyncio.run(add(ctx(plan), change="launch", result_id=result_id, site_id="test/other"))
    assert replace["applied"]["replaces"] == "Good"
    checks = asyncio.run(add(ctx(), change="checklist", items=["Pack the reserve"]))
    assert checks["applied"] == {"change": "checklist", "items": ["Pack the reserve"]}
