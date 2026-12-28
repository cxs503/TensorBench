#!/usr/bin/env python3
"""Generate benchmarks/cases/index.json from benchmarks/cases/*/spec.json.

Every case directory that contains a ``spec.json`` contributes one entry with
its case id, anchor, lifecycle status and declared metric names. Cases without
an anchor (the pre-existing resistance cases) are listed with a null anchor so
that the index still covers every case on disk.

Usage:
    python3 benchmarks/cases/build_index.py            # write index.json
    python3 benchmarks/cases/build_index.py --check     # fail if index.json is stale
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

SCHEMA_VERSION = "1.0.0"
DEFAULT_CASES_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT = DEFAULT_CASES_DIR / "index.json"


def _case_id(spec: Mapping[str, Any], directory: str) -> str:
    anchor = spec.get("anchor")
    if isinstance(anchor, Mapping) and anchor.get("case_id"):
        return str(anchor["case_id"])
    workload = spec.get("workload") or {}
    config = workload.get("configuration")
    if isinstance(config, Mapping) and config.get("case_id"):
        return str(config["case_id"])
    command = workload.get("command")
    if isinstance(command, list) and "--case_id" in command:
        position = command.index("--case_id")
        if position + 1 < len(command) and str(command[position + 1]).strip():
            return str(command[position + 1])
    return directory


def _anchor(spec: Mapping[str, Any]) -> dict[str, Any] | None:
    anchor = spec.get("anchor")
    if not isinstance(anchor, Mapping):
        return None
    return {
        "anchor_id": anchor.get("anchor_id"),
        "agenda_item": anchor.get("agenda_item"),
        "case_id": anchor.get("case_id"),
        "target_repo": anchor.get("target_repo"),
    }


def _status(spec: Mapping[str, Any]) -> tuple[str, str]:
    """Case lifecycle status: top-level ``status`` wins over benchmark.status."""
    if spec.get("status"):
        return str(spec["status"]), "spec.status"
    benchmark = spec.get("benchmark") or {}
    return str(benchmark.get("status", "unknown")), "benchmark.status"


def _metrics(spec: Mapping[str, Any]) -> list[str]:
    names = []
    for item in spec.get("metrics") or []:
        if isinstance(item, Mapping) and item.get("name"):
            names.append(str(item["name"]))
    return names


def build_index(cases_dir: str | Path = DEFAULT_CASES_DIR) -> dict[str, Any]:
    """Deterministically build the case index from every ``*/spec.json``."""
    root = Path(cases_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"cases directory not found: {root}")
    entries: list[dict[str, Any]] = []
    for spec_path in sorted(root.glob("*/spec.json")):
        directory = spec_path.parent.name
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read {spec_path.name} in {directory}: {type(exc).__name__}") from exc
        if not isinstance(spec, dict):
            raise ValueError(f"spec in {directory} is not a JSON object")
        status, source = _status(spec)
        benchmark = spec.get("benchmark") or {}
        entries.append(
            {
                "id": _case_id(spec, directory),
                "directory": directory,
                "benchmark_id": benchmark.get("benchmark_id"),
                "name": benchmark.get("name"),
                "anchor": _anchor(spec),
                "status": status,
                "status_source": source,
                "metrics": _metrics(spec),
                "spec": f"{root.name}/{directory}/spec.json",
            }
        )
    ids = [entry["id"] for entry in entries]
    duplicates = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
    if duplicates:
        raise ValueError("duplicate case ids: " + ", ".join(duplicates))
    status_counts: dict[str, int] = {}
    for entry in entries:
        status_counts[entry["status"]] = status_counts.get(entry["status"], 0) + 1
    return {
        "schema_version": SCHEMA_VERSION,
        "generator": "benchmarks/cases/build_index.py",
        "cases_dir": root.name,
        "case_count": len(entries),
        "status_counts": dict(sorted(status_counts.items())),
        "cases": entries,
    }


def render(index: Mapping[str, Any]) -> str:
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the TensorBench case index")
    parser.add_argument("--cases-dir", default=str(DEFAULT_CASES_DIR))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--check", action="store_true", help="exit 1 when the output file is stale")
    args = parser.parse_args(argv)

    index = build_index(args.cases_dir)
    text = render(index)
    output = Path(args.output)
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != text:
            print(f"index is stale: {output.name} differs from a fresh build", file=sys.stderr)
            return 1
        print(f"index OK: {index['case_count']} cases, statuses {index['status_counts']}")
        return 0
    output.write_text(text, encoding="utf-8")
    print(f"wrote {output.name}: {index['case_count']} cases, statuses {index['status_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
