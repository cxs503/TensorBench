"""Recompute engineering productivity metrics from ledgers and round registries."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENGINEERING_DIR = ROOT / "engineering"
METRIC_NAMES = ("rounds_closed", "defects_closed", "independent_pass", "level_ups")
LEVELS = ("L0", "L1", "L2", "L3", "L4", "L5")


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _day(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _in_range(value: date | None, start: date | None, end: date | None) -> bool:
    if value is None:
        return True
    if start is not None and value < start:
        return False
    if end is not None and value > end:
        return False
    return True


def compute_metrics(
    ledger_path: Path = DEFAULT_ENGINEERING_DIR / "maturity_ledger.json",
    engineering_dir: Path = DEFAULT_ENGINEERING_DIR,
    start: date | None = None,
    end: date | None = None,
) -> dict[str, Any]:
    """Recompute the four mandated metrics and their optional daily aggregation."""
    totals = {name: 0 for name in METRIC_NAMES}
    by_day: dict[str, dict[str, int]] = defaultdict(lambda: {name: 0 for name in METRIC_NAMES})
    inputs: list[str] = []
    notes: list[str] = []

    def record(metric: str, timestamp: Any) -> None:
        if not _in_range(_day(timestamp), start, end):
            return
        totals[metric] += 1
        day = _day(timestamp)
        if day is not None:
            by_day[day.isoformat()][metric] += 1

    round_paths = sorted(engineering_dir.rglob("ROUND_*.json")) if engineering_dir.is_dir() else []
    seen_rounds: set[tuple[str, int]] = set()
    for path in round_paths:
        inputs.append(str(path))
        data = _load(path)
        if not isinstance(data, dict) or data.get("status") != "closed":
            continue
        key = (str(data.get("scenario")), int(data.get("round", 0)))
        if key in seen_rounds:
            notes.append(f"duplicate closed round ignored: {key[0]} r{key[1]}")
            continue
        seen_rounds.add(key)
        record("rounds_closed", data.get("closed_at"))
        if data.get("verdict") == "PASS":
            record("independent_pass", data.get("verified_at") or data.get("closed_at"))

    defect_paths = sorted(engineering_dir.rglob("defects.json")) if engineering_dir.is_dir() else []
    seen_defects: set[str] = set()
    for path in defect_paths:
        inputs.append(str(path))
        data = _load(path)
        defects = data.get("defects", []) if isinstance(data, dict) else []
        if not isinstance(defects, list):
            continue
        for defect in defects:
            if not isinstance(defect, dict) or defect.get("status") != "closed":
                continue
            defect_id = str(defect.get("id", ""))
            if defect_id in seen_defects:
                notes.append(f"duplicate closed defect ignored: {defect_id}")
                continue
            seen_defects.add(defect_id)
            closure = defect.get("closure") if isinstance(defect.get("closure"), dict) else {}
            record("defects_closed", closure.get("verified_at"))

    if ledger_path.is_file():
        inputs.append(str(ledger_path))
        ledger = _load(ledger_path)
        entries = ledger.get("entries", []) if isinstance(ledger, dict) else []
        if isinstance(entries, list):
            seen_entries: set[str] = set()
            for entry in entries:
                if not isinstance(entry, dict) or entry.get("status") != "verified":
                    continue
                previous = entry.get("previous_level")
                current = entry.get("level")
                if previous not in LEVELS or current not in LEVELS:
                    continue
                if LEVELS.index(current) <= LEVELS.index(previous):
                    continue
                entry_id = str(entry.get("id", ""))
                if entry_id in seen_entries:
                    notes.append(f"duplicate upgraded ledger entry ignored: {entry_id}")
                    continue
                seen_entries.add(entry_id)
                record("level_ups", entry.get("verified_at"))
    else:
        notes.append(f"ledger input does not exist: {ledger_path}")

    if not inputs:
        notes.append("no ledger, round, or defect inputs found; all metrics are zero")
    return {
        "metrics": totals,
        "by_day": {day: by_day[day] for day in sorted(by_day)},
        "inputs": inputs,
        "notes": notes,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    summary = subparsers.add_parser("summary", help="recompute productivity metrics as JSON")
    summary.add_argument("--ledger", type=Path, default=DEFAULT_ENGINEERING_DIR / "maturity_ledger.json")
    summary.add_argument("--engineering-dir", type=Path, default=DEFAULT_ENGINEERING_DIR)
    summary.add_argument("--from", dest="start", type=date.fromisoformat)
    summary.add_argument("--to", dest="end", type=date.fromisoformat)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = compute_metrics(args.ledger, args.engineering_dir, args.start, args.end)
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(f"productivity summary failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
