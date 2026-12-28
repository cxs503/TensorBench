#!/usr/bin/env python3
"""Self-check for docs/research/review_agenda_2026-12.json (anchor RV-VISION-A1).

Checks:
  1. review JSON parses;
  2. item ids correspond 1:1 with the agenda item ids (same set, same order);
  3. verdict is one of PASS / FIX / DUPLICATE / DROP;
  4. every item has non-empty evidence and reasons;
  5. ledger_check.status is one of NOVEL / OVERLAP / PARTIAL / UNCHECKED, and
     add_case items must not be UNCHECKED;
  6. required fields present; suggested_fix required for FIX items;
     wave1.action in {dev, add_case_spec, split, reuse, none};
  7. verdict_counts matches the actual counts.

Usage:
  python3 docs/research/check_review_agenda_2026-12.py            # human summary
  python3 docs/research/check_review_agenda_2026-12.py --json     # machine output

Exit code 0 = all checks pass, 1 = at least one check failed.
"""
from __future__ import annotations

import json
import sys

REVIEW = "docs/research/review_agenda_2026-12.json"
AGENDA = "docs/research/agenda_2026-12.json"

VERDICTS = {"PASS", "FIX", "DUPLICATE", "DROP"}
LEDGER_STATUSES = {"NOVEL", "OVERLAP", "PARTIAL", "UNCHECKED"}
WAVE1_ACTIONS = {"dev", "add_case_spec", "split", "reuse", "none"}
REQUIRED = [
    "id", "verdict", "reasons", "evidence", "ledger_check",
    "numeric_check", "cost_sanity", "falsifiability", "wave1",
]


def main(argv: list[str]) -> int:
    errors: list[str] = []
    try:
        review = json.load(open(REVIEW, encoding="utf-8"))
        agenda = json.load(open(AGENDA, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"FAIL: cannot parse JSON: {e}")
        return 1

    items = review.get("items", [])
    agenda_ids = [it["id"] for it in agenda["items"]]
    review_ids = [it.get("id") for it in items]

    if review_ids != agenda_ids:
        errors.append(
            f"ids mismatch: agenda={agenda_ids} review={review_ids}")

    counts: dict[str, int] = {}
    for it in items:
        tag = it.get("id", "<no-id>")
        for f in REQUIRED:
            if f not in it:
                errors.append(f"{tag}: missing field {f}")
        v = it.get("verdict")
        if v not in VERDICTS:
            errors.append(f"{tag}: verdict {v!r} not in {sorted(VERDICTS)}")
        counts[v] = counts.get(v, 0) + 1
        if not it.get("evidence"):
            errors.append(f"{tag}: evidence empty")
        if not it.get("reasons"):
            errors.append(f"{tag}: reasons empty")
        lc = it.get("ledger_check") or {}
        st = lc.get("status")
        if st not in LEDGER_STATUSES:
            errors.append(f"{tag}: ledger_check.status {st!r} invalid")
        if v == "FIX" and not it.get("suggested_fix"):
            errors.append(f"{tag}: FIX item without suggested_fix")
        w1 = (it.get("wave1") or {}).get("action")
        if w1 not in WAVE1_ACTIONS:
            errors.append(f"{tag}: wave1.action {w1!r} invalid")
        # add_case items must have a checked ledger status
        aitem = next((a for a in agenda["items"] if a["id"] == tag), None)
        if aitem and aitem.get("type") == "add_case" and st == "UNCHECKED":
            errors.append(f"{tag}: add_case item with ledger_check UNCHECKED")

    declared = review.get("verdict_counts", {})
    for k in ("PASS", "FIX", "DUPLICATE", "DROP"):
        if declared.get(k, 0) != counts.get(k, 0):
            errors.append(
                f"verdict_counts[{k}]={declared.get(k, 0)} != actual {counts.get(k, 0)}")

    if "--json" in argv:
        print(json.dumps({
            "items": len(items),
            "counts": counts,
            "errors": errors,
            "status": "PASS" if not errors else "FAIL",
        }, ensure_ascii=False))
    else:
        print(f"review={REVIEW} items={len(items)} counts={counts}")
        for it in items:
            print(f"  [{it.get('verdict')}] {it.get('id')} "
                  f"ledger={(it.get('ledger_check') or {}).get('status')} "
                  f"wave1={(it.get('wave1') or {}).get('action')}")
        for e in errors:
            print(f"  ERROR: {e}")
        print("PASS" if not errors else "FAIL")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
