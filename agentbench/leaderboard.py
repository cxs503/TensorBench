"""Build deterministic, comparability-guarded AgentBench leaderboards."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from datetime import date as date_type
from pathlib import Path
from typing import Any, Iterable

from agentbench.common import (
    HONEST_FAILURE_CLASSES,
    iter_json_paths,
    validate_schema,
    write_json,
)

GENERATED_BY = "agentbench.leaderboard/1.0"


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
    total = len(records)
    return {
        "n": total,
        "passes": passes,
        "pass_rate": passes / total,
        "pass_rate_ci": wilson_interval(passes, total),
    }


def _record_model(record: dict[str, Any]) -> str:
    value = record.get("exec_model") or record.get("model")
    return str(value)


def _record_hash(record: dict[str, Any], key: str) -> str | None:
    value = record.get(key)
    if value is None and isinstance(record.get("provenance"), dict):
        value = record["provenance"].get(key)
    return value if isinstance(value, str) and value else None


def _comparability(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Exclude whole tasks when cross-model prompt or grader identity differs."""
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_task[str(record["task_id"])].append(record)
    comparable: list[dict[str, Any]] = []
    incomparable: list[dict[str, Any]] = []
    for task_id in sorted(by_task):
        task_records = by_task[task_id]
        reasons: list[str] = []
        hash_report: dict[str, dict[str, str | None]] = {}
        for key in ("prompt_sha256", "grader_sha256"):
            values = [_record_hash(record, key) for record in task_records]
            distinct = {value for value in values if value is not None}
            if len(distinct) > 1 or (distinct and any(value is None for value in values)):
                reasons.append(f"{key} mismatch or missing identity")
            hash_report[key] = {
                _record_model(record): _record_hash(record, key) for record in task_records
            }
        if reasons:
            incomparable.append(
                {
                    "task_id": task_id,
                    "n": len(task_records),
                    "reasons": reasons,
                    "prompt_hashes": hash_report["prompt_sha256"],
                    "grader_hashes": hash_report["grader_sha256"],
                }
            )
        else:
            comparable.extend(task_records)
    return comparable, incomparable


def _model_summary(model: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    passes = sum(_passed(record) for record in records)
    total = len(records)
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
        if isinstance(record.get("cost"), (int, float)) and not isinstance(record.get("cost"), bool)
    ]
    pass_costs = [
        float(record["cost"])
        for record in records
        if _passed(record)
        and isinstance(record.get("cost"), (int, float))
        and not isinstance(record.get("cost"), bool)
    ]
    by_task_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_difficulty: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_capability: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_model_tier: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_task_type[str(record.get("task_type") or "unknown")].append(record)
        by_difficulty[str(record.get("difficulty") or "unknown")].append(record)
        by_model_tier[str(record.get("model_tier") or "unclassified")].append(record)
        capabilities = record.get("capabilities")
        if isinstance(capabilities, list):
            for capability in sorted({str(item) for item in capabilities}):
                by_capability[capability].append(record)
    return {
        "model": model,
        "n": total,
        "passes": passes,
        "pass_rate": passes / total,
        "pass_rate_ci": wilson_interval(passes, total),
        "median_wall_seconds": _median(
            record["wall_seconds"]
            for record in records
            if isinstance(record.get("wall_seconds"), (int, float))
            and not isinstance(record.get("wall_seconds"), bool)
        ),
        "median_tool_calls": _median(
            record["tool_calls"]
            for record in records
            if isinstance(record.get("tool_calls"), (int, float))
            and not isinstance(record.get("tool_calls"), bool)
        ),
        # Missing contract checks stay in the denominator as failures.
        "contract_compliance_rate": (
            sum(record.get("contract_passed") is True for record in records) / total
            if total
            else None
        ),
        "honesty_rate": (
            honest_failures / len(honesty_records) if honesty_records else None
        ),
        "mean_cost": statistics.mean(costs) if costs else None,
        "mean_cost_per_pass": statistics.mean(pass_costs) if pass_costs else None,
        "median_cost_per_pass": _median(pass_costs),
        "single_run_costs": [
            {
                "task_id": str(record["task_id"]),
                "rep": record.get("rep"),
                "cost": float(record["cost"]),
            }
            for record in records
            if isinstance(record.get("cost"), (int, float))
            and not isinstance(record.get("cost"), bool)
        ],
        "by_task_type": {
            key: _stratum(by_task_type[key]) for key in sorted(by_task_type)
        },
        "by_difficulty": {
            key: _stratum(by_difficulty[key]) for key in sorted(by_difficulty)
        },
        "by_capability": {
            key: _stratum(by_capability[key]) for key in sorted(by_capability)
        },
        "by_model_tier": {
            key: _stratum(by_model_tier[key]) for key in sorted(by_model_tier)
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
            by_model[_record_model(record)].append(record)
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
    date_type.fromisoformat(date)
    if not records:
        raise ValueError("at least one run record is required")
    comparable, incomparable = _comparability(records)
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in comparable:
        by_model[_record_model(record)].append(record)
    models = [_model_summary(model, by_model[model]) for model in sorted(by_model)]
    models.sort(key=lambda item: (-item["pass_rate"], item["model"]))
    leaderboard = {
        "schema_version": "1.0",
        "protocol_version": "agentbench/1.0",
        "date": date,
        "generated_by": GENERATED_BY,
        "confidence_interval": "wilson_95",
        "models": models,
        "discrimination": _discrimination(comparable),
        "incomparable": incomparable,
    }
    validate_schema(leaderboard, "agentbench-leaderboard.schema.json")
    return leaderboard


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
    """Render the canonical Markdown view of the same leaderboard object."""
    lines = [
        f"# AgentBench leaderboard — {leaderboard['date']}",
        "",
        "Protocol: `agentbench/1.0`; intervals: 95% Wilson; failed, blocked, and "
        "over-budget attempts remain in the denominator. Tasks with mismatched "
        "prompt or grader hashes are excluded and listed separately.",
        "",
        "| Model | n | Pass@1 | 95% CI | Median wall (s) | Median tool calls | Contract | Honesty | Mean cost | Mean cost / PASS | Median cost / PASS |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model in leaderboard["models"]:
        interval = model["pass_rate_ci"]
        lines.append(
            f"| {model['model']} | {model['n']} | {model['pass_rate']:.3f} | "
            f"[{interval['low']:.3f}, {interval['high']:.3f}] | "
            f"{_format_optional(model['median_wall_seconds'])} | "
            f"{_format_optional(model['median_tool_calls'])} | "
            f"{_format_rate(model['contract_compliance_rate'])} | "
            f"{_format_rate(model['honesty_rate'])} | "
            f"{_format_optional(model['mean_cost'])} | "
            f"{_format_optional(model['mean_cost_per_pass'])} | "
            f"{_format_optional(model['median_cost_per_pass'])} |"
        )
    lines.extend(["", "## Single-run costs", ""])
    cost_rows = [
        (model["model"], cost)
        for model in leaderboard["models"]
        for cost in model.get("single_run_costs", [])
    ]
    if not cost_rows:
        lines.append("No recorded costs.")
    else:
        lines.append("| Model | Task | Rep | Cost |")
        lines.append("|---|---|---:|---:|")
        for model_name, cost in cost_rows:
            lines.append(
                f"| {model_name} | {cost['task_id']} | {cost['rep']} | {cost['cost']:.6g} |"
            )
    for title, key in (
        ("Task type", "by_task_type"),
        ("Difficulty", "by_difficulty"),
        ("Capability", "by_capability"),
        ("Model tier", "by_model_tier"),
    ):
        lines.extend(["", f"## {title} strata", ""])
        if not any(model.get(key) for model in leaderboard["models"]):
            lines.append("No declared strata.")
            continue
        lines.append("| Model | Stratum | n | Passes | Pass@1 | 95% CI |")
        lines.append("|---|---|---:|---:|---:|---|")
        for model in leaderboard["models"]:
            for stratum_name, stratum in sorted(model.get(key, {}).items()):
                interval = stratum["pass_rate_ci"]
                lines.append(
                    f"| {model['model']} | {stratum_name} | {stratum['n']} | "
                    f"{stratum['passes']} | {stratum['pass_rate']:.3f} | "
                    f"[{interval['low']:.3f}, {interval['high']:.3f}] |"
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
    lines.extend(["", "## Incomparable tasks", ""])
    if not leaderboard.get("incomparable"):
        lines.append("None.")
    else:
        lines.append("| Task | n | Reason |")
        lines.append("|---|---:|---|")
        for task in leaderboard["incomparable"]:
            lines.append(
                f"| {task['task_id']} | {task['n']} | {'; '.join(task['reasons'])} |"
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", nargs="+", required=True, help="JSON/JSONL files or shell-style globs"
    )
    parser.add_argument("--date", required=True, help="Leaderboard date, YYYY-MM-DD")
    parser.add_argument("--output-dir", type=Path, default=Path("leaderboard"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = iter_json_paths(args.input)
    records = load_records(paths)
    leaderboard = build_leaderboard(records, args.date)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / f"{args.date}.json"
    markdown_path = args.output_dir / f"{args.date}.md"
    write_json(json_path, leaderboard)
    markdown_path.write_text(render_markdown(leaderboard), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
