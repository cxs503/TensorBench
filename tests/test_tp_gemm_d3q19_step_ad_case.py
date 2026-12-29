"""Tests for the TP-GEMM-D3Q19-STEP-AD case spec, result and case index.

Contract-only: validates the spec and the registered result against their
schemas, recomputes every criterion verdict from the recorded metric value and
the spec threshold, checks the re-pin record (pinned.json) and the reference
artifact, and checks the case index.  Does not import torch, does not check out
any sibling repo, and runs in a few seconds.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = REPO_ROOT / "benchmarks" / "cases" / "tp_gemm_d3q19_step_ad"
CASES_DIR = REPO_ROOT / "benchmarks" / "cases"
INDEX_PATH = CASES_DIR / "index.json"
SPEC_PATH = CASE_DIR / "spec.json"
RESULT_PATH = CASE_DIR / "result.json"
RESULT_SCHEMA = REPO_ROOT / "schemas" / "benchmark-result.schema.json"
PINNED_PATH = CASE_DIR / "pinned.json"
REFERENCE_PATH = CASE_DIR / "reference_artifact.json"

SCOPES = ("tensorlbm", "tensordg", "tensorfvm")
PINNED_KEYS = {"tensorlbm": "TensorLBM", "tensordg": "TensorDG", "tensorfvm": "TensorFVM"}
METRICS = (
    "forward_rel_diff_fp64",
    "grad_rel_l2_vs_centred_fd",
    "step_wallclock_ratio_module_vs_native",
)

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_spec_respects_benchmark_contract_and_workload_contracts():
    from tensorbench.criteria import metric_contracts
    from tensorbench.runner import _validate_spec

    spec = _load(SPEC_PATH)
    _validate_spec(spec)

    assert spec["benchmark"]["status"] == "experimental"
    assert spec["benchmark"]["benchmark_id"] == "tensorbench.gemm.tp_gemm_d3q19_step_ad"
    assert spec["workload"]["command"]
    assert spec["protocol"]["repetitions"] == 9
    assert spec["protocol"]["warmup"] == 1

    # Three base metrics, each expanded to the three declared scopes.
    contracts = metric_contracts(spec)
    assert {"forward_rel_diff_fp64", "grad_rel_l2_vs_centred_fd",
            "step_wallclock_ratio_module_vs_native"} <= set(contracts)
    scoped = {
        key for key in contracts
        if key.startswith(("forward_rel_diff_fp64::", "grad_rel_l2_vs_centred_fd::",
                          "step_wallclock_ratio_module_vs_native::"))
    }
    assert len(scoped) == 9
    assert {key.split("::", 1)[1] for key in scoped} == set(SCOPES)

    # The thresholds are fixed by the agenda item and must not drift.
    thresholds = {
        (c["metric"], c["scope"]): (c["comparator"], c["threshold"])
        for c in spec["acceptance"]["criteria"]
    }
    expected = {
        "forward_rel_diff_fp64": 1e-12,
        "grad_rel_l2_vs_centred_fd": 1e-05,
        "step_wallclock_ratio_module_vs_native": 1.05,
    }
    assert len(thresholds) == 9
    for metric in METRICS:
        for scope in SCOPES:
            assert thresholds[(metric, scope)] == ("<=", expected[metric])


def test_result_matches_schema_and_records_criteria_verdicts():
    spec = _load(SPEC_PATH)
    result = _load(RESULT_PATH)
    pinned = _load(PINNED_PATH)

    schema = _load(RESULT_SCHEMA)
    validator = Draft202012Validator(schema)
    errors = list(validator.iter_errors(result))
    assert not errors, f"result.json does not match schema: {[e.message for e in errors]}"

    assert result["schema_version"] == "1.2.0"
    assert result["benchmark"]["benchmark_id"] == spec["benchmark"]["benchmark_id"]
    assert result["implementation"]["project"] == "TensorPhysics"
    assert result["implementation"]["dirty"] is False
    assert result["workload"]["repetitions"] == 9

    # The re-pin record (pinned.json) and the registered result must name the
    # same TensorPhysics commit, and every solver commit must be pinned too.
    pinned_sha = pinned["repositories"]["TensorPhysics"]["commit"]
    assert len(pinned_sha) == 40
    assert result["implementation"]["revision"] == pinned_sha
    assert set(pinned["repositories"]) == {"TensorPhysics", *PINNED_KEYS.values()}
    for scope in SCOPES:
        assert len(pinned["repositories"][PINNED_KEYS[scope]]["commit"]) == 40

    # 9 criteria = 3 metrics x 3 scopes; each verdict is recomputed here from
    # the recorded metric value and the spec threshold.
    crit = result["acceptance"]["criteria"]
    assert len(crit) == 9
    assert {(c["metric"], c["scope"]) for c in crit} == {
        (m, s) for m in METRICS for s in SCOPES
    }
    spec_crit = {(c["metric"], c["scope"]): c for c in spec["acceptance"]["criteria"]}
    # recorded metric values keyed by (metric, scope) from the metrics section
    metric_values = {
        (m["name"], m["scope"]): m["value"]
        for m in result["metrics"]
        if "scope" in m
    }
    assert len(metric_values) == 9

    passed_count = 0
    for c in crit:
        key = (c["metric"], c["scope"])
        declared = spec_crit[key]
        assert c["comparator"] == declared["comparator"]
        assert c["threshold"] == declared["threshold"]
        assert c["value"] == metric_values[key]
        ok = (
            c["value"] <= c["threshold"]
            if c["comparator"] == "<="
            else c["value"] >= c["threshold"]
        )
        assert c["passed"] is ok, f"{key}: verdict does not follow from value and threshold"
        assert c["state"] == ("passed" if ok else "failed")
        passed_count += int(ok)

    assert result["acceptance"]["criteria_total"] == 9
    assert result["acceptance"]["criteria_passed"] == passed_count
    assert result["acceptance"]["status"] == ("passed" if passed_count == 9 else "failed")
    assert result["score"]["criteria_total"] == 9
    assert result["score"]["criteria_passed"] == passed_count
    assert result["score"]["value"] == passed_count / 9
    assert result["score"]["status"] == result["acceptance"]["status"]

    # The primary metric is the step wall-clock ratio; its reported value is
    # the worst scope in the declared better direction (lower is better).
    primary = result["score"]["primary_metric"]
    assert primary["name"] == "step_wallclock_ratio_module_vs_native"
    ratios = [metric_values[(primary["name"], s)] for s in SCOPES]
    assert primary["value"] == max(ratios)

    # This re-registration run passes all nine criteria at the optimized
    # module; the first registration's honest FAIL on criterion (c) for
    # tensorfvm is preserved as history in reference_artifact.json.
    assert passed_count == 9
    assert result["acceptance"]["status"] == "passed"
    assert result["validation"]["execution"] == "passed"
    assert result["validation"]["correctness"] == "passed"

    reference = _load(REFERENCE_PATH)
    first = reference["history"]["first_registration"]
    first_fvm = first["metrics"]["step_wallclock_ratio_module_vs_native::tensorfvm"]
    assert first_fvm > 1.05
    assert first["revision"] != pinned_sha


def test_reference_artifact_mirrors_pinned_evidence():
    pinned = _load(PINNED_PATH)
    reference = _load(REFERENCE_PATH)
    result = _load(RESULT_PATH)

    pinned_sha = pinned["repositories"]["TensorPhysics"]["commit"]
    assert reference["promoted_from"]["revision"] == pinned_sha
    runs = reference["promoted_from"]["runs"]
    assert set(runs) == {"run1", "run2"}
    for name, run in runs.items():
        assert len(run["metrics_json_sha256"]) == 64
        assert set(run["metrics"]) == {
            f"{m}::{s}" for m in METRICS for s in SCOPES
        }
        manifest = run["run_manifest"]
        assert manifest["seed"]
        assert manifest["fd_step"] > 0
        assert manifest["timing"]["samples_per_stage"] == 9
        assert manifest["timing"]["warmup_per_path"] == 1
        assert manifest["timing"]["aggregation"] == "median"
        assert set(manifest["pinned_commits"]) == set(SCOPES)
        for scope in SCOPES:
            assert manifest["pinned_commits"][scope]["commit"] == (
                pinned["repositories"][PINNED_KEYS[scope]]["commit"]
            )

    # this_run mirrors the registered result values exactly.
    this_run = reference["this_run"]
    assert this_run["revision"] == result["implementation"]["revision"]
    assert this_run["run_id"] == result["run_id"]
    recorded = {
        f"{c['metric']}::{c['scope']}": c["value"]
        for c in result["acceptance"]["criteria"]
    }
    assert this_run["metrics"] == recorded

    # side-by-side rows cover all nine metrics and stay consistent with the
    # evidence sets they quote.
    rows = {row["metric"]: row for row in reference["side_by_side"]}
    assert set(rows) == set(recorded)
    for key, row in rows.items():
        assert row["this_run"] == recorded[key]
        assert row["run1"] == runs["run1"]["metrics"][key]
        assert row["run2"] == runs["run2"]["metrics"][key]
        assert row["consistent"] is True
        assert row["verdict_this_run"] == row["verdict_run1"] == row["verdict_run2"] == "PASS"


def test_index_lists_case_as_experimental():
    index = _load(INDEX_PATH)
    assert index["case_count"] == 12
    entry = next(c for c in index["cases"] if c["id"] == "tp_gemm_d3q19_step_ad")
    assert entry["status"] == "experimental"
    # The index is regenerated from the case specs on disk; the two counts must
    # be consistent with the total number of cases.
    assert sum(index["status_counts"].values()) == index["case_count"]
