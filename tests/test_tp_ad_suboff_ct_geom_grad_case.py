"""Tests for the TP-AD-SUBOFF-CT-GEOM-GRAD case spec, result and reference artifact.

Contract-only: validates the registered result against the result schema and
checks the spec / result / reference-artifact fields (status experimental, the
10 predeclared acceptance criteria each PASS/FAIL, the missing-scope criteria
FAIL, and the forward-field criterion for the LBM scope FAIL with a recorded
value above the 1e-12 threshold).  Does not import torch, does not check out
any sibling repo, and runs in a few seconds.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = REPO_ROOT / "benchmarks" / "cases" / "tp_ad_suboff_ct_geom_grad"
CASES_DIR = REPO_ROOT / "benchmarks" / "cases"
INDEX_PATH = CASES_DIR / "index.json"
SPEC_PATH = CASE_DIR / "spec.json"
RESULT_PATH = CASE_DIR / "result.json"
REFERENCE_ARTIFACT_PATH = CASE_DIR / "reference_artifact.json"
RESULT_SCHEMA = REPO_ROOT / "schemas" / "benchmark-result.schema.json"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_spec_is_registered_as_experimental():
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    assert spec["benchmark"]["status"] == "experimental"
    assert spec["benchmark"]["benchmark_id"] == "tensorbench.ad.tp_ad_suboff_ct_geom_grad"
    assert spec["anchor"]["case_id"] == "TP-AD-SUBOFF-CT-GEOM-GRAD"
    assert spec["anchor"]["anchor_id"] == "W1P-AG-02S"
    # the spec's criteria / metrics / protocol / geometry-gate text are untouched
    assert len(spec["acceptance"]["criteria"]) == 10
    assert spec["protocol"]["repetitions"] == 1
    assert spec["protocol"]["warmup"] == 0
    gate = [c for c in spec["acceptance"]["criteria"] if c["metric"] == "geometry_gate_pass"]
    assert len(gate) == 1
    assert gate[0]["comparator"] == ">=" and gate[0]["threshold"] == 1.0


def test_result_matches_schema_and_records_honest_fail():
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    result = json.loads(RESULT_PATH.read_text(encoding="utf-8"))

    schema = json.loads(RESULT_SCHEMA.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = list(validator.iter_errors(result))
    assert not errors, f"result.json does not match schema: {[e.message for e in errors]}"

    assert result["schema_version"] == "1.2.0"
    assert result["benchmark"]["benchmark_id"] == spec["benchmark"]["benchmark_id"]
    assert result["implementation"]["project"] == "TensorPhysics"
    assert result["implementation"]["revision"] == "091d179465964399484197bbe78f400c62bd2d14"
    assert result["implementation"]["dirty"] is False
    assert result["workload"]["repetitions"] == 1

    # 10 criteria = 5 metrics x 3 scopes (geometry gate single); 2 PASS / 8 FAIL.
    assert result["acceptance"]["criteria_total"] == 10
    assert result["acceptance"]["criteria_passed"] == 2
    assert result["acceptance"]["status"] == "failed"

    by_id = {c["criterion_id"]: c for c in result["acceptance"]["criteria"]}
    # every criterion has a PASS/FAIL state
    assert all(c["state"] in ("passed", "failed") for c in result["acceptance"]["criteria"])
    # the LBM FP64/FP32 gradient criteria pass
    assert by_id["grad_rel_error_fp64_vs_centred_fd_lbm"]["state"] == "passed"
    assert by_id["grad_rel_error_fp32_vs_centred_fd_fp64_lbm"]["state"] == "passed"
    # the missing-scope (fem/fvm) criteria are FAIL
    for cid in ("grad_rel_error_fp64_vs_centred_fd_fem",
                "grad_rel_error_fp64_vs_centred_fd_fvm",
                "grad_rel_error_fp32_vs_centred_fd_fp64_fem",
                "grad_rel_error_fp32_vs_centred_fd_fp64_fvm",
                "forward_field_rel_diff_fem",
                "forward_field_rel_diff_fvm"):
        assert by_id[cid]["state"] == "failed"
        assert by_id[cid]["value"] is None
    # the forward-field criterion for the LBM scope is FAIL with a value > 1e-12
    fwd = by_id["forward_field_rel_diff_lbm"]
    assert fwd["state"] == "failed"
    assert fwd["value"] > 1e-12
    # the geometry-gate criterion follows the spec text (FAIL)
    assert by_id["geometry_gate_pass"]["state"] == "failed"
    assert by_id["geometry_gate_pass"]["value"] == 0.0


def test_reference_artifact_promotes_the_pinned_evidence():
    ref = json.loads(REFERENCE_ARTIFACT_PATH.read_text(encoding="utf-8"))
    promoted = ref["promoted_from"]
    assert promoted["repo"] == "TensorPhysics"
    assert promoted["revision"] == "091d179465964399484197bbe78f400c62bd2d14"
    assert promoted["path"] == "benchmarks/suboff_ct_geom_grad/"
    # 15 flat metrics, verbatim from the sibling metrics.json
    assert len(promoted["metrics"]) == 15
    assert promoted["metrics"]["grad_rel_error_fp64_vs_centred_fd::lbm"] == 0.0007297261187279634
    assert promoted["metrics"]["forward_field_rel_diff::lbm"] == 2.6612417717201907e-06
    assert promoted["metrics"]["geometry_gate_pass::fem"] == 0.0
    # the side-by-side table covers all 15 metrics
    assert len(ref["side_by_side"]) == 15
    # the LBM scope is bit-identical between the evidence and this run
    lbm_rows = [r for r in ref["side_by_side"] if r["metric"].endswith("::lbm")]
    assert all(r["consistent"] for r in lbm_rows)


def test_index_lists_case_as_experimental():
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    assert index["case_count"] == 12
    entry = next(c for c in index["cases"] if c["id"] == "TP-AD-SUBOFF-CT-GEOM-GRAD")
    assert entry["status"] == "experimental"
    # The index is regenerated from the case specs on disk; the two counts must
    # be consistent with the total number of cases.
    assert sum(index["status_counts"].values()) == index["case_count"]
