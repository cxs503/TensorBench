#!/usr/bin/env python3
"""Self-check for docs/research/agenda_2026-12.json (anchor VISION-A1).

Validates, without network access and without executing any benchmark:
  * JSON parses and top-level envelope is present;
  * every item carries the fields required by the VISION-A1 task sheet;
  * item ids are unique and ranks are continuous 1..N (8 <= N <= 12);
  * benchmark_anchor.case_id exists under benchmarks/cases/ for type=dev;
    for type=add_case the case id must NOT yet exist and a reference source
    (numeric value or closed-form/literature expression) must be declared;
  * cost_estimate / deliverable / acceptance shapes are complete.

Usage:
    python3 docs/research/check_agenda_2026-12.py            # human summary
    python3 docs/research/check_agenda_2026-12.py --json     # machine output

Exit code 0 = all checks pass, 1 = at least one check failed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
AGENDA_PATH = HERE / "agenda_2026-12.json"
CASES_DIR = REPO_ROOT / "benchmarks" / "cases"

REQUIRED_ITEM_FIELDS = [
    "id", "rank", "title_zh", "title_en", "hypothesis", "type", "target_repo",
    "benchmark_anchor", "baseline", "expected_gain", "cost_estimate", "risk",
    "difficulty", "deliverable", "acceptance", "prerequisites",
]
REQUIRED_ANCHOR_FIELDS = ["case_id", "metric", "reference_value", "tolerance", "comparator", "source"]
ALLOWED_COMPARATORS = {"rel_error<=", "abs_error<=", "<=", ">="}
ALLOWED_TYPES = {"dev", "add_case"}
ALLOWED_RISK = {"low", "medium", "high"}
ALLOWED_DIFFICULTY = {"easy", "medium", "hard"}
REQUIRED_COST_FIELDS = ["gpu_h", "cpu_node_h", "wall_h"]
REQUIRED_DELIVERABLE_FIELDS = ["type", "files", "pr_title_en"]
REQUIRED_ACCEPTANCE_FIELDS = ["pass", "fail"]
MIN_ITEMS, MAX_ITEMS = 8, 12


def known_cases() -> set[str]:
    """Case ids that already exist under benchmarks/cases/ (dir name or benchmark_id)."""
    known: set[str] = set()
    if not CASES_DIR.is_dir():
        return known
    for spec in sorted(CASES_DIR.glob("*/spec.json")):
        known.add(spec.parent.name)
        try:
            data = json.loads(spec.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        bid = (data.get("benchmark") or {}).get("benchmark_id")
        if bid:
            known.add(bid)
    return known


def check_item(item: dict, index: int, known: set[str]) -> list[str]:
    errs: list[str] = []
    tag = item.get("id") if isinstance(item.get("id"), str) else f"items[{index}]"

    for field in REQUIRED_ITEM_FIELDS:
        if field not in item:
            errs.append(f"{tag}: missing field '{field}'")
    if errs:
        return errs

    for field in ("id", "title_zh", "title_en", "hypothesis", "target_repo", "expected_gain"):
        if not isinstance(item[field], str) or not item[field].strip():
            errs.append(f"{tag}: '{field}' must be a non-empty string")

    if item["type"] not in ALLOWED_TYPES:
        errs.append(f"{tag}: type '{item['type']}' not in {sorted(ALLOWED_TYPES)}")
    if item["risk"] not in ALLOWED_RISK:
        errs.append(f"{tag}: risk '{item['risk']}' not in {sorted(ALLOWED_RISK)}")
    if item["difficulty"] not in ALLOWED_DIFFICULTY:
        errs.append(f"{tag}: difficulty '{item['difficulty']}' not in {sorted(ALLOWED_DIFFICULTY)}")

    anchor = item["benchmark_anchor"]
    if not isinstance(anchor, dict):
        errs.append(f"{tag}: benchmark_anchor must be an object")
    else:
        for field in REQUIRED_ANCHOR_FIELDS:
            if field not in anchor:
                errs.append(f"{tag}: benchmark_anchor missing '{field}'")
        case_id = anchor.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            errs.append(f"{tag}: benchmark_anchor.case_id must be a non-empty string")
        else:
            exists = case_id in known
            if item["type"] == "dev" and not exists:
                errs.append(
                    f"{tag}: type=dev requires case_id '{case_id}' to exist under benchmarks/cases/ "
                    f"(known: {sorted(known)})"
                )
            if item["type"] == "add_case" and exists:
                errs.append(
                    f"{tag}: type=add_case but case_id '{case_id}' already exists under "
                    "benchmarks/cases/ (use type=dev or a new case id)"
                )
        tol = anchor.get("tolerance")
        if not isinstance(tol, (int, float)) or tol <= 0:
            errs.append(f"{tag}: benchmark_anchor.tolerance must be a positive number")
        if anchor.get("comparator") not in ALLOWED_COMPARATORS:
            errs.append(
                f"{tag}: benchmark_anchor.comparator '{anchor.get('comparator')}' not in "
                f"{sorted(ALLOWED_COMPARATORS)}"
            )
        if not isinstance(anchor.get("source"), str) or not anchor["source"].strip():
            errs.append(f"{tag}: benchmark_anchor.source must be a non-empty string")
        ref_val = anchor.get("reference_value")
        ref_expr = anchor.get("reference_expr")
        if ref_val is not None and not isinstance(ref_val, (int, float)):
            errs.append(f"{tag}: benchmark_anchor.reference_value must be numeric or null")
        if ref_val is None and not (isinstance(ref_expr, str) and ref_expr.strip()):
            errs.append(
                f"{tag}: benchmark_anchor needs numeric reference_value or non-empty reference_expr"
            )

    baseline = item["baseline"]
    if not isinstance(baseline, dict) or not {"metric", "value", "where"} <= set(baseline):
        errs.append(f"{tag}: baseline must contain metric/value/where")

    cost = item["cost_estimate"]
    if not isinstance(cost, dict):
        errs.append(f"{tag}: cost_estimate must be an object")
    else:
        for field in REQUIRED_COST_FIELDS:
            if field not in cost:
                errs.append(f"{tag}: cost_estimate missing '{field}'")
            elif not isinstance(cost[field], (int, float)) or cost[field] < 0:
                errs.append(f"{tag}: cost_estimate.{field} must be a non-negative number")

    deliverable = item["deliverable"]
    if not isinstance(deliverable, dict):
        errs.append(f"{tag}: deliverable must be an object")
    else:
        for field in REQUIRED_DELIVERABLE_FIELDS:
            if field not in deliverable:
                errs.append(f"{tag}: deliverable missing '{field}'")
        if isinstance(deliverable.get("files"), list) and not deliverable["files"]:
            errs.append(f"{tag}: deliverable.files must not be empty")

    acceptance = item["acceptance"]
    if not isinstance(acceptance, dict):
        errs.append(f"{tag}: acceptance must be an object")
    else:
        for field in REQUIRED_ACCEPTANCE_FIELDS:
            if not isinstance(acceptance.get(field), str) or not acceptance[field].strip():
                errs.append(f"{tag}: acceptance.{field} must be a non-empty string")

    if not isinstance(item["prerequisites"], list):
        errs.append(f"{tag}: prerequisites must be a list")

    return errs


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    errors: list[str] = []
    warnings: list[str] = []

    if not AGENDA_PATH.is_file():
        print(f"FAIL: {AGENDA_PATH} does not exist")
        return 1
    try:
        agenda = json.loads(AGENDA_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"FAIL: agenda is not parseable JSON: {exc}")
        return 1
    if not isinstance(agenda, dict):
        print("FAIL: agenda root must be a JSON object")
        return 1

    items = agenda.get("items")
    if not isinstance(items, list):
        print("FAIL: agenda.items must be a list")
        return 1
    if not (MIN_ITEMS <= len(items) <= MAX_ITEMS):
        errors.append(f"agenda has {len(items)} items, expected {MIN_ITEMS}..{MAX_ITEMS}")

    known = known_cases()
    ids: list[str] = []
    ranks: list[int] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"items[{index}]: must be an object")
            continue
        errors.extend(check_item(item, index, known))
        if isinstance(item.get("id"), str):
            ids.append(item["id"])
        if isinstance(item.get("rank"), int):
            ranks.append(item["rank"])

    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        errors.append(f"duplicate item ids: {duplicates}")
    expected_ranks = list(range(1, len(items) + 1))
    if sorted(ranks) != expected_ranks:
        errors.append(f"ranks must be continuous 1..{len(items)}, got {sorted(ranks)}")

    # rank order should follow the declared rank field strictly
    ordered = [it for it in items if isinstance(it, dict) and isinstance(it.get("rank"), int)]
    if [it["rank"] for it in ordered] != sorted(it["rank"] for it in ordered):
        warnings.append("items are not listed in rank order (ranks are still unique/continuous)")

    result = {
        "agenda": str(AGENDA_PATH.relative_to(REPO_ROOT)),
        "items": len(items),
        "by_type": {
            "dev": sum(1 for it in items if isinstance(it, dict) and it.get("type") == "dev"),
            "add_case": sum(1 for it in items if isinstance(it, dict) and it.get("type") == "add_case"),
        },
        "known_cases": sorted(known),
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
    }
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"agenda={result['agenda']} items={result['items']} "
              f"dev={result['by_type']['dev']} add_case={result['by_type']['add_case']}")
        print(f"known cases under benchmarks/cases/: {result['known_cases']}")
        for it in items:
            if not isinstance(it, dict):
                continue
            anchor = it.get("benchmark_anchor") or {}
            print(f"  [{it.get('rank')}] {it.get('id')} {it.get('type')} "
                  f"{it.get('target_repo')} anchor={anchor.get('case_id')} "
                  f"metric={anchor.get('metric')} tol={anchor.get('tolerance')}")
        for w in warnings:
            print(f"WARN: {w}")
        for e in errors:
            print(f"ERROR: {e}")
        print(result["status"])
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
