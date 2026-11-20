"""Score proposal runs against the flights of their target date.

Definitions (also in evaluation/track-validation/README.md):
- The *candidates* of a run are the launches find_launch_sites checked; flights elsewhere don't count.
- A candidate launch counts as *flown* on a day when it has at least `min_flights` matched flights.
- The *tool layer* is the set find_launch_sites proposed; the *LLM layer* is the launches the agent recommended.
- A day with no flights at all, at any launch, has *no observations*: the absence of flights may just be missing
  data, so its runs are not scored.
- The *popularity baseline* recommends the candidates with the most flights before the target date, as many as
  the run recommended (at least 3). The oracle should beat it; otherwise it has only learned which sites are busy.
"""

from collections import Counter
from datetime import date, time
from pathlib import Path

from pydantic import BaseModel

from . import DATA_DIR
from .schema import Flight, ProposalRun
from .store import flight_dates, read_flights, read_proposal_runs

RATING_SCORE = {"recommended": 3, "marginal": 2, "not_recommended": 1}
SUGGESTED = ("recommended", "marginal")


class RunScore(BaseModel):
    run_id: str
    target_date: date
    query_id: str
    model: str
    effort: str
    prompt: str
    scored: bool
    reason_unscored: str | None = None
    candidates: int
    abstained: int
    """Launches the agent rated insufficient_data."""
    flights_at_candidates: int = 0
    flown: list[str] = []
    recommended: list[str] = []
    """The launches the agent suggested (rated recommended or marginal), best first."""
    precision: float | None = None
    """Share of suggested launches that were flown."""
    recall: float | None = None
    """Share of flown candidates that were suggested."""
    hit_at_1: float | None = None
    hit_at_3: float | None = None
    spearman: float | None = None
    """Rank correlation over all candidates of the agent's rating (recommended > marginal > not suggested or
    not recommended) with their flights; candidates rated insufficient_data are left out."""
    window_coverage: float | None = None
    """Share of flights at recommended launches that took off inside the proposed window."""
    not_recommended_but_flown: dict[str, int] = {}
    tool_proposed: int = 0
    tool_precision: float | None = None
    """Share of the launches find_launch_sites proposed that were flown."""
    tool_recall: float | None = None
    tool_window_coverage: float | None = None
    """Share of flights at tool-proposed launches that took off in an hour the tool said fits."""
    flown_but_not_tool_proposed: dict[str, int] = {}
    """Flown launches the wind/rain/cloud rules turned down: review these first (too strict, or pilots flew anyway)."""
    baseline_recommended: list[str] = []
    baseline_precision: float | None = None
    baseline_hit_at_3: float | None = None


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx, vy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ry)
    return None if vx == 0 or vy == 0 else round(cov / (vx * vy) ** 0.5, 3)


def _hit_at(ranked: list[str], flown: set[str], k: int) -> float | None:
    top = ranked[:k]
    return round(sum(s in flown for s in top) / len(top), 3) if top else None


def _in_window(t: time | None, start: time | None, end: time | None) -> bool | None:
    if t is None or start is None or end is None:
        return None
    return start <= t <= end


def fit_hours(windows: list[str]) -> set[int]:
    """{10, 11, 12, 13} from ["10:00-13:00"]."""
    hours: set[int] = set()
    for w in windows:
        first, _, last = w.partition("-")
        hours |= set(range(int(first[:2]), int((last or first)[:2]) + 1))
    return hours


def _share(part: set, whole: set) -> float | None:
    return round(len(part & whole) / len(whole), 3) if whole else None


def score_run(run: ProposalRun, day_flights: list[Flight], history: Counter, min_flights: int = 1) -> RunScore:
    candidates = set(run.candidates)
    rated = {p.site_id: p for p in run.proposals if p.rating != "insufficient_data"}
    base = RunScore(
        run_id=run.run_id,
        target_date=run.target_date,
        query_id=run.query_id,
        model=run.model,
        effort=run.effort,
        prompt=run.prompt,
        scored=False,
        candidates=len(candidates),
        abstained=sum(p.rating == "insufficient_data" for p in run.proposals),
    )
    if not run.tool_called:
        return base.model_copy(update={"reason_unscored": "the agent did not call find_launch_sites"})
    if not day_flights:
        return base.model_copy(update={"reason_unscored": "no observations that day"})

    counts = Counter(f.site_id for f in day_flights if f.site_id in candidates)
    flown = {s for s, n in counts.items() if n >= min_flights}
    # Suggested = recommended or marginal: the agent was asked to list only launches it would suggest.
    # Order: recommended before marginal, then by rank, then in the order the agent listed them.
    order = {p.site_id: i for i, p in enumerate(run.proposals)}
    recommended = sorted(
        (p for p in rated.values() if p.rating in SUGGESTED),
        key=lambda p: (p.rating != "recommended", p.rank is None, p.rank or 0, order[p.site_id]),
    )
    rec_ids = [p.site_id for p in recommended]

    in_window = [
        _in_window(f.takeoff_time, rated[f.site_id].window_start, rated[f.site_id].window_end)
        for f in day_flights
        if f.site_id in rec_ids
    ]
    in_window = [w for w in in_window if w is not None]

    tool = {t.site_id: fit_hours(t.hours_that_fit) for t in run.tool_proposed}
    tool_in_window = [f.takeoff_time.hour in tool[f.site_id] for f in day_flights if f.site_id in tool and f.takeoff_time]

    unsure = {p.site_id for p in run.proposals if p.rating == "insufficient_data"}
    ranked_ids = sorted(candidates - unsure)
    llm_score = {s: RATING_SCORE[rated[s].rating] if s in rated else 1 for s in ranked_ids}
    k_baseline = max(3, len(rec_ids))
    baseline = [s for s, _ in sorted(((s, history[s]) for s in candidates if history[s]), key=lambda x: (-x[1], x[0]))]
    baseline = baseline[:k_baseline]

    return base.model_copy(
        update={
            "scored": True,
            "flights_at_candidates": sum(counts.values()),
            "flown": sorted(flown),
            "recommended": rec_ids,
            "precision": _share(flown, set(rec_ids)),
            "recall": _share(set(rec_ids), flown),
            "hit_at_1": _hit_at(rec_ids, flown, 1),
            "hit_at_3": _hit_at(rec_ids, flown, 3),
            "spearman": spearman([llm_score[s] for s in ranked_ids], [counts[s] for s in ranked_ids]),
            "window_coverage": round(sum(in_window) / len(in_window), 3) if in_window else None,
            "not_recommended_but_flown": {
                s: counts[s] for s in sorted(flown) if s in rated and rated[s].rating == "not_recommended"
            },
            "tool_proposed": len(tool),
            "tool_precision": _share(flown, set(tool)),
            "tool_recall": _share(set(tool), flown),
            "tool_window_coverage": round(sum(tool_in_window) / len(tool_in_window), 3) if tool_in_window else None,
            "flown_but_not_tool_proposed": {s: counts[s] for s in sorted(flown - set(tool))},
            "baseline_recommended": baseline,
            "baseline_precision": _share(flown, set(baseline)),
            "baseline_hit_at_3": _hit_at(baseline, flown, 3),
        }
    )


def history_before(day: date, data_dir: Path = DATA_DIR) -> Counter:
    """Flights per site on all logged days before `day`: the popularity baseline never sees the future."""
    counts: Counter = Counter()
    for d in flight_dates(data_dir):
        if d < day:
            counts.update(f.site_id for f in read_flights(d, data_dir) if f.site_id)
    return counts


def score_day(day: date, data_dir: Path = DATA_DIR, min_flights: int = 1) -> list[RunScore]:
    flights = read_flights(day, data_dir)
    history = history_before(day, data_dir)
    return [score_run(run, flights, history, min_flights) for run in read_proposal_runs(day, data_dir)]


def summarise(scores: list[RunScore]) -> dict[str, dict]:
    """Mean of each metric per (model, effort, prompt) configuration, over scored runs."""
    groups: dict[str, list[RunScore]] = {}
    for s in scores:
        if s.scored:
            groups.setdefault(f"{s.model} / {s.effort} / prompt {s.prompt}", []).append(s)
    metrics = (
        "precision", "recall", "hit_at_1", "hit_at_3", "spearman", "window_coverage",
        "tool_precision", "tool_recall", "tool_window_coverage", "baseline_precision", "baseline_hit_at_3",
    )  # fmt: skip
    summary = {}
    for key, runs in groups.items():
        row: dict[str, float | int | None] = {"runs": len(runs)}
        for m in metrics:
            values = [getattr(r, m) for r in runs if getattr(r, m) is not None]
            row[m] = round(sum(values) / len(values), 3) if values else None
            row[f"{m}_n"] = len(values)
        summary[key] = row
    return summary
