"""Recheck existing AG-01 benchmark and detect stale consumer pins.

No new performance samples are generated. A passing archive is not proof of
integration on a newer owner or consumer revision.
"""
import argparse
import json
import math
from pathlib import Path

from tensorbench.criteria import aggregate, evaluate_criteria, metric_key


def inspect(case, snapshot):
    spec = json.loads((case / "spec.json").read_text())
    result = json.loads((case / "result.json").read_text())
    pins = json.loads((case / "pinned.json").read_text())["repositories"]
    if result["benchmark"]["benchmark_id"] != spec["benchmark"]["benchmark_id"] or result["benchmark"]["version"] != spec["benchmark"]["version"]:
        raise ValueError("spec/result identity mismatch")
    if result["implementation"]["revision"] != pins["TensorPhysics"]["commit"] or result["implementation"].get("dirty") is not False:
        raise ValueError("owner pin mismatch or dirty")
    if result["execution"]["status"] != "success":
        raise ValueError("execution not successful")
    criteria = spec["acceptance"]["criteria"]
    keys = {metric_key(c["metric"], c.get("scope")) for c in criteria}
    values = {}
    for metric in result["metrics"]:
        key = metric_key(metric["name"], metric.get("scope"))
        if key not in keys:
            continue
        samples = metric["samples"]
        if key in values or len(samples) != 9 or any(type(v) not in (int,float) or not math.isfinite(v) for v in samples):
            raise ValueError("invalid samples")
        value = aggregate(samples, "median")
        if not math.isclose(value, metric["value"], rel_tol=1e-14, abs_tol=0):
            raise ValueError("archived metric mismatch")
        values[key] = value
    if len(criteria) != 9 or keys != set(values):
        raise ValueError("incomplete AG-01 metrics")
    score = evaluate_criteria(spec, values)
    drift = {name: {"pin": row["commit"], "observed": snapshot.get(name),
                    "matches": row["commit"] == snapshot.get(name)}
             for name, row in pins.items()}
    return {"case": result["benchmark"]["benchmark_id"], "run_id": result["run_id"],
            "archive_recheck": score["status"], "criteria_count": len(criteria),
            "metrics": values, "pin_drift": drift,
            "current_revision_evidence": all(x["matches"] for x in drift.values()) and score["status"] == "passed",
            "new_timing_measurements": False, "migration_authorized": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    report = inspect(args.case, json.loads(args.snapshot.read_text()))
    print(json.dumps(report, indent=2, allow_nan=False))
    raise SystemExit(0 if report["current_revision_evidence"] else 1)
