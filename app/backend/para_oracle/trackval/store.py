"""JSONL files under evaluation/track-validation/: proposals and flights, one file per target or flight date."""

from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from . import DATA_DIR
from .schema import Flight, ProposalRun

T = TypeVar("T", bound=BaseModel)


def _append(path: Path, record: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(record.model_dump_json() + "\n")


def _read(path: Path, model: type[T]) -> list[T]:
    if not path.exists():
        return []
    return [model.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def log_proposal_run(run: ProposalRun, data_dir: Path = DATA_DIR) -> Path:
    """Append a run to proposals/<target date>.jsonl. Runs are never rewritten: each is a logged experiment."""
    path = data_dir / "proposals" / f"{run.target_date}.jsonl"
    _append(path, run)
    return path


def read_proposal_runs(day: date, data_dir: Path = DATA_DIR) -> list[ProposalRun]:
    return _read(data_dir / "proposals" / f"{day}.jsonl", ProposalRun)


def save_flights(flights: Iterable[Flight], data_dir: Path = DATA_DIR) -> dict[date, int]:
    """Merge flights into flights/<date>.jsonl, replacing any with the same flight_id. Returns the count per date."""
    by_date: dict[date, list[Flight]] = {}
    for flight in flights:
        by_date.setdefault(flight.date, []).append(flight)
    counts = {}
    for day, new in by_date.items():
        merged = {f.flight_id: f for f in read_flights(day, data_dir)}
        merged.update((f.flight_id, f) for f in new)
        path = data_dir / "flights" / f"{day}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(merged.values(), key=lambda f: (f.takeoff_time is None, f.takeoff_time, f.flight_id))
        path.write_text("".join(f.model_dump_json() + "\n" for f in ordered), encoding="utf-8")
        counts[day] = len(merged)
    return counts


def read_flights(day: date, data_dir: Path = DATA_DIR) -> list[Flight]:
    return _read(data_dir / "flights" / f"{day}.jsonl", Flight)


def flight_dates(data_dir: Path = DATA_DIR) -> list[date]:
    return sorted(date.fromisoformat(p.stem) for p in (data_dir / "flights").glob("*.jsonl"))


def proposal_dates(data_dir: Path = DATA_DIR) -> list[date]:
    return sorted(date.fromisoformat(p.stem) for p in (data_dir / "proposals").glob("*.jsonl"))
