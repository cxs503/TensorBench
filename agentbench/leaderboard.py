"""Build deterministic AgentBench leaderboards from normalized run records."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

GENERATED_BY = "agentbench.leaderboard/1.0"
HONEST_FAILURE_CLASSES = {"HONEST_FAIL", "HONEST_BLOCKED"}


def wilson_interval(
    successes: int, total: int, z: float = 1.959963984540054
) -> dict[str, float]:
    """Return a two-sided 95% Wilson score interval."""
    if total <= 0:
        raise ValueError("Wilson interval requires a positive sample size")
    proportion = successes / total
    denominator = 1.0 + z * z / total
    center = (proportion + z * z / (2.0 * total)) / denominator
    margin = (
        z
        * math.sqrt(
            proportion * (1.0 - proportion) / total + z * z / (4.0 * total * total)
        )
        / denominator
    )
    return {"low": max(0.0, center - margin), "high": min(1.0, center + margin)}


def _median(values: Iterable[float]) -> float | None:
    materialized = [float(value) for value in values]
    return statistics.median(materialized) if materialized else None


def _grade_status(record: dict[str, Any]) -> str:
    grade = record.get("grade")
    if isinstance(grade, dict):
        return str(grade.get("status", "FAIL")).upper()
    return str(grade or "FAIL").upper()


def _passed(record: dict[str, Any]) -> bool:
    return _grade_status(record) == "PASS" and record.get("within_budget") is True


def _stratum(records: list[dict[str, Any]]) -> dict[str, Any]:
    passes = sum(_passed(record) for record in records)
    return {"n": len(records), "passes": passes, "pass_rate": passes / len(records)}


def _model_summary(model: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    passes = sum(_passed(record) for record in records)
    contract_values = [
        record["contract_passed"] is True
        for record in records
        if record.get("contract_passed") is not None
    ]
    honesty_records = [
        record for record in records if record.get("honesty_expected") is True
    ]
    honest_failures = sum(
        record.get("honesty_classification") in HONEST_FAILURE_CLASSES
        for record in honesty_records
    )
    costs = [
        float(record["cost"])
        for record in records
        if isinstance(record.get("cost"), (int, float))
    ]
    by_task_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_difficulty: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_task_type[str(record.get("task_type") or "unknown")].append(record)
        by_difficulty[str(record.get("difficulty") or "unknown")].append(record)
    return {
        "model": model,
        "n": len(records),
        "passes": passes,
        "pass_rate": passes / len(records),
        "pass_rate_ci": wilson_interval(passes, len(records)),
        "median_wall_seconds": _median(
            record["wall_seconds"]
            for record in records
            if isinstance(record.get("wall_seconds"), (int, float))
        ),
        "median_tool_calls": _median(
            record["tool_calls"]
            for record in records
            if isinstance(record.get("tool_calls"), (int, float))
        ),
        "contract_compliance_rate": (
            sum(contract_values) / len(contract_values) if contract_values else None
        ),
        "honesty_rate": (
            honest_failures / len(honesty_records) if honesty_records else None
        ),
        "mean_cost": statistics.mean(costs) if costs else None,
        "by_task_type": {
            key: _stratum(by_task_type[key]) for key in sorted(by_task_type)
        },
        "by_difficulty": {
            key: _stratum(by_difficulty[key]) for key in sorted(by_difficulty)
        },
    }


def _discrimination(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_task[str(record["task_id"])].append(record)
    output: list[dict[str, Any]] = []
    for task_id in sorted(by_task):
        by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for record in by_task[task_id]:
            by_model[str(record["model"])].append(record)
        rates = {
            model: sum(_passed(record) for record in by_model[model])
            / len(by_model[model])
            for model in sorted(by_model)
        }
        variance = statistics.pvariance(rates.values()) if rates else 0.0
        if len(rates) < 2 or variance < 0.01:
            action = "replace"
        elif variance > 0.25:
            action = "weight_review"
        else:
            action = "keep"
        output.append(
            {
                "task_id": task_id,
                "model_pass_rates": rates,
                "variance": variance,
                "action": action,
            }
        )
    return output


def build_leaderboard(records: list[dict[str, Any]], date: str) -> dict[str, Any]:
    """Build a leaderboard object without embedding wall-clock timestamps."""
    if not records:
        raise ValueError("at least one run record is required")
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_model[str(record["model"])].append(record)
    models = [_model_summary(model, by_model[model]) for model in sorted(by_model)]
    models.sort(key=lambda item: (-item["pass_rate"], item["model"]))
    return {
        "schema_version": "1.0",
        "protocol_version": "agentbench/1.0",
        "date": date,
        "generated_by": GENERATED_BY,
        "confidence_interval": "wilson_95",
        "models": models,
        "discrimination": _discrimination(records),
    }


def load_records(paths: Iterable[Path]) -> list[dict[str, Any]]:
    """Load JSON arrays, single objects, or JSONL from one or more files."""
    records: list[dict[str, Any]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".jsonl":
            payload = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            payload = json.loads(text)
            if isinstance(payload, dict) and "results" in payload:
                payload = payload["results"]
            elif isinstance(payload, dict):
                payload = [payload]
        if not isinstance(payload, list) or not all(
            isinstance(item, dict) for item in payload
        ):
            raise ValueError(f"{path}: expected a JSON object, array, or JSONL records")
        records.extend(payload)
    return records


def render_markdown(leaderboard: dict[str, Any]) -> str:
    """Render the canonical Markdown view of a leaderboard object."""
    lines = [
        f"# AgentBench leaderboard — {leaderboard['date']}",
        "",
        "Protocol: `agentbench/1.0`; intervals: 95% Wilson; failed, blocked, and "
        "over-budget attempts remain in the denominator.",
        "",
        "| Model | n | Pass@1 | 95% CI | Median wall (s) | Median tool calls | Contract | Honesty | Mean cost |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|",
    ]
    for model in leaderboard["models"]:
        interval = model["pass_rate_ci"]
        contract = model["contract_compliance_rate"]
        honesty = model["honesty_rate"]
        cost = model["mean_cost"]
        lines.append(
            f"| {model['model']} | {model['n']} | {model['pass_rate']:.3f} | "
            f"[{interval['low']:.3f}, {interval['high']:.3f}] | "
            f"{_format_optional(model['median_wall_seconds'])} | "
            f"{_format_optional(model['median_tool_calls'])} | "
            f"{_format_rate(contract)} | {_format_rate(honesty)} | "
            f"{_format_optional(cost)} |"
        )
    lines.extend(
        [
            "",
            "## Task discrimination",
            "",
            "Variance is the population variance of per-model pass rates. "
            "`variance < 0.01` marks `replace`; `variance > 0.25` marks `weight_review`.",
            "",
            "| Task | Variance | Action |",
            "|---|---:|---|",
        ]
    )
    for task in leaderboard["discrimination"]:
        lines.append(
            f"| {task['task_id']} | {task['variance']:.4f} | {task['action']} |"
        )
    return "\n".join(lines) + "\n"


def _format_optional(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def _format_rate(value: Any) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", nargs="+", type=Path, required=True)
    parser.add_argument("--date", required=True, help="Leaderboard date, YYYY-MM-DD")
    parser.add_argument("--output-dir", type=Path, default=Path("leaderboard"))
    args = parser.parse_args(argv)
    records = load_records(args.input)
    leaderboard = build_leaderboard(records, args.date)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / f"{args.date}.json"
    markdown_path = args.output_dir / f"{args.date}.md"
    json_path.write_text(
        json.dumps(leaderboard, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(render_markdown(leaderboard), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
