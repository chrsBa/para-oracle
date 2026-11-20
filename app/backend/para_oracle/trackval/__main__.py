"""Command line: `uv run --env-file .env python -m para_oracle.trackval <command>` from app/backend."""

import argparse
import asyncio
import json
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models.test import TestModel

from . import DATA_DIR, igc, xcontest
from .compare import score_day, summarise
from .matching import load_aliases, match_flight
from .schema import Flight
from .sites import load_launches
from .snapshot import load_queries, run_snapshot
from .store import flight_dates, log_proposal_run, proposal_dates, read_flights, save_flights


def tomorrow() -> date:
    return datetime.now(ZoneInfo("Europe/Zurich")).date() + timedelta(days=1)


def cmd_snapshot(args) -> None:
    from ..main import agent, settings  # builds the chat's agent and its stores; only this command needs them

    # The chat's TestModel answers only in text; this one fills in ProposalSet, calling no tools.
    model = TestModel(call_tools=[]) if settings.model == "test" else None

    queries = [q for q in load_queries() if not args.query or q.id in args.query]
    if not queries:
        sys.exit(f"no query matches {args.query}; see {DATA_DIR / 'queries.json'}")
    for query in queries:
        try:
            run = asyncio.run(run_snapshot(agent, settings, query, args.date, model))
        except UnexpectedModelBehavior as error:
            # Not logged as a run: there are no proposals to score. Rerun the query, or note the failure rate.
            print(f"{query.id}: FAILED, {error}", file=sys.stderr)
            continue
        path = log_proposal_run(run, DATA_DIR)
        ratings = Counter(p.rating for p in run.proposals)
        print(
            f"{query.id}: run {run.run_id}, {len(run.candidates)} launches checked, {len(run.tool_proposed)} "
            f"proposed by the tool, agent: {dict(ratings)} -> {path}"
        )


def _ingest(flights: list[Flight]) -> None:
    launches, aliases = load_launches(), load_aliases()
    matched = [match_flight(f, launches, aliases) for f in flights]
    for day, total in sorted(save_flights(matched, DATA_DIR).items()):
        print(f"{day}: {total} flights stored")
    unmatched = sum(f.site_id is None for f in matched)
    print(f"read {len(matched)} flights, {len(matched) - unmatched} matched to a launch, {unmatched} unmatched")


def cmd_ingest_xcontest(args) -> None:
    flights = []
    for path in args.files:
        found = xcontest.read_file(path)
        if not found:
            print(f"warning: no flights found in {path}", file=sys.stderr)
        flights += found
    _ingest(flights)


def cmd_ingest_igc(args) -> None:
    flights = []
    for path in args.files:
        if flight := igc.read_file(path):
            flights.append(flight)
        else:
            print(f"warning: no flight detected in {path}", file=sys.stderr)
    _ingest(flights)


def cmd_rematch(_args) -> None:
    """Re-run the matching on every stored flight, e.g. after editing site_aliases.json."""
    _ingest([f for d in flight_dates(DATA_DIR) for f in read_flights(d, DATA_DIR)])


def cmd_unmatched(_args) -> None:
    names = Counter(
        f.launch_name or f"({f.takeoff_lat}, {f.takeoff_lon})"
        for d in flight_dates(DATA_DIR)
        for f in read_flights(d, DATA_DIR)
        if f.site_id is None
    )
    for name, n in names.most_common():
        print(f"{n:5d}  {name}")


def cmd_compare(args) -> None:
    days = proposal_dates(DATA_DIR) if args.all else [args.date]
    scores = []
    results = DATA_DIR / "results"
    results.mkdir(parents=True, exist_ok=True)
    for day in days:
        day_scores = score_day(day, DATA_DIR, args.min_flights)
        if not day_scores:
            print(f"{day}: no proposals logged")
            continue
        (results / f"{day}.json").write_text(
            json.dumps([s.model_dump(mode="json") for s in day_scores], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        for s in day_scores:
            if s.scored:
                print(
                    f"{day} {s.query_id} {s.run_id}: {len(s.flown)} of {s.candidates} candidates flown. "
                    f"Precision agent {s.precision}, tool {s.tool_precision}, popularity {s.baseline_precision}; "
                    f"recall agent {s.recall}, tool {s.tool_recall}; hit@3 agent {s.hit_at_3}, "
                    f"popularity {s.baseline_hit_at_3}"
                )
            else:
                print(f"{day} {s.query_id} {s.run_id}: not scored, {s.reason_unscored}")
        scores += day_scores
    summary = summarise(scores)
    (results / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for key, row in summary.items():
        print(f"\n{key}: {json.dumps(row)}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m para_oracle.trackval", description=__doc__)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("snapshot", help="ask the agent to rate the candidates of each query and log the proposals")
    p.add_argument("--date", type=date.fromisoformat, default=tomorrow(), help="target date (default: tomorrow)")
    p.add_argument("--query", action="append", help="query id from queries.json (default: all)")
    p.set_defaults(func=cmd_snapshot)

    p = sub.add_parser("ingest-xcontest", help="read saved XContest daily-score pages (.html) or hand-copied .csv")
    p.add_argument("files", nargs="+", type=Path)
    p.set_defaults(func=cmd_ingest_xcontest)

    p = sub.add_parser("ingest-igc", help="read IGC track files")
    p.add_argument("files", nargs="+", type=Path)
    p.set_defaults(func=cmd_ingest_igc)

    p = sub.add_parser("rematch", help="match all stored flights to launches again (after editing site_aliases.json)")
    p.set_defaults(func=cmd_rematch)

    p = sub.add_parser("unmatched", help="list launch names that match no launch, most frequent first")
    p.set_defaults(func=cmd_unmatched)

    p = sub.add_parser("compare", help="score the proposals of a day (or all days) against the flights")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--date", type=date.fromisoformat)
    group.add_argument("--all", action="store_true")
    p.add_argument("--min-flights", type=int, default=1, help="flights needed for a launch to count as flown")
    p.set_defaults(func=cmd_compare)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
