"""Fail-closed qualification screening; not scientific certification.

The policy and independent review are controlled inputs, not solver output.
Existing TensorBench result records remain the source of measurements.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

LEVELS = {
    1: ("implementation",),
    2: ("analytic_verification", "convergence", "invariants"),
    3: ("external_validation", "engineering_scale", "robustness"),
    4: ("blind_validation", "independent_reproduction", "delivery"),
    5: ("production_history", "customer_acceptance"),
}
SHA = re.compile(r"^[0-9a-f]{40}$")


def _nonblank_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _distinct_identities(reviewer: object, producer: object) -> bool:
    # Conservative alias check only; identity authentication remains external.
    return (_nonblank_text(reviewer) and _nonblank_text(producer)
            and reviewer.strip().casefold() != producer.strip().casefold())


def screen(policy: dict, reviews: list[dict], ci: str) -> dict:
    """Return highest contiguous evidence level, with explicit blockers.

    The reviewer must inspect the linked TensorBench result and its raw
    artifacts before issuing a review. This function does not authenticate
    reviewers or infer scientific truth from metadata. One scope/revision only.
    """
    if not SHA.fullmatch(policy.get("revision", "")):
        raise ValueError("full commit SHA required")
    if not policy.get("scope") or not policy.get("project"):
        raise ValueError("scope and project required")
    requirements = policy["criteria"]
    if set(requirements) != {k for items in LEVELS.values() for k in items}:
        raise ValueError("policy must declare every required criterion")
    by_id = {}
    for item in reviews:
        key = item["criterion"]
        if key not in requirements or key in by_id:
            raise ValueError("unknown or duplicate review criterion")
        by_id[key] = item
    blockers = {}
    for key, contract in requirements.items():
        item = by_id.get(key)
        if not isinstance(contract, dict) or not contract.get("protocol"):
            raise ValueError("criterion requires an approved protocol")
        reason = None
        if item is None:
            reason = "missing"
        elif any(item.get(k) != policy[k] for k in ("project", "scope", "revision")):
            reason = "stale_or_wrong_scope"
        elif item.get("protocol") != contract["protocol"]:
            reason = "wrong_protocol"
        elif item.get("verdict") != "pass":
            reason = item.get("verdict") if item.get("verdict") in ("fail", "withheld") else "unreviewed"
        elif not _distinct_identities(item.get("reviewer"), item.get("producer")):
            reason = "independence_missing"
        elif (not _nonblank_text(item.get("evidence_uri"))
              or not isinstance(item.get("evidence_sha256"), str)
              or not re.fullmatch(r"[0-9a-f]{64}", item["evidence_sha256"])):
            reason = "untraceable"
        elif key in ("external_validation", "blind_validation") and item.get("reference_kind") != "experiment":
            reason = "not_experimental_validation"
        else:
            for metric, rule in contract.get("metrics", {}).items():
                value = item.get("metrics", {}).get(metric)
                if (type(value) not in (float, int) or not math.isfinite(value)
                    or rule["op"] not in ("<=", ">=")
                    or not math.isfinite(rule["threshold"])
                    or (rule["op"] == "<=" and value > rule["threshold"])
                    or (rule["op"] == ">=" and value < rule["threshold"])):
                    reason = "metric_missing_or_out_of_bounds"
                    break
        if reason:
            blockers[key] = reason
    level = 0
    for n, keys in LEVELS.items():
        if any(k in blockers for k in keys) or (n >= 3 and ci != "success"):
            break
        level = n
    return {"scope": policy["scope"], "revision": policy["revision"],
            "screened_level": level, "ci": ci, "blockers": blockers,
            "engineering_release": False,
            "note": "screen only; release requires authorized domain sign-off"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument("--ci", choices=["success", "failure", "pending", "unknown"], required=True)
    parser.add_argument("--target", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    result = screen(json.loads(args.policy.read_text()), json.loads(args.reviews.read_text()), args.ci)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["screened_level"] >= args.target else 1


if __name__ == "__main__":
    raise SystemExit(main())
