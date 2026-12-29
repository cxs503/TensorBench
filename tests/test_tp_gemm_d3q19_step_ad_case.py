"""Tests for the TP-GEMM-D3Q19-STEP-AD case spec, result and case index.

Contract-only: validates the spec and the registered result against their
schemas and checks the case index.  Does not import torch, does not check out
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

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_spec_respects_benchmark_contract_and_workload_contracts():
    from tensorbench.criteria import metric_contracts
    from tensorbench.runner import _validate_spec

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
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
    assert {key.split("::", 1)[1] for key in scoped} == {"tensorlbm", "tensordg", "tensorfvm"}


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
    assert result["implementation"]["revision"] == "e618de5229cf81c22dfeceac7f20e6f93512a2f"
    assert result["implementation"]["dirty"] is False
    assert result["workload"]["repetitions"] == 9

    # 9 criteria = 3 metrics x 3 scopes; 8 PASS / 1 FAIL (tensorfvm wall-clock).
    assert result["acceptance"]["criteria_total"] == 9
    assert result["acceptance"]["criteria_passed"] == 8
    assert result["acceptance"]["status"] == "failed"

    failed = [c for c in result["acceptance"]["criteria"] if c["state"] == "failed"]
    assert len(failed) == 1
    assert failed[0]["metric"] == "step_wallclock_ratio_module_vs_native"
    assert failed[0]["scope"] == "tensorfvm"
    assert failed[0]["value"] > 1.05


def test_index_lists_case_as_experimental():
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    assert index["case_count"] == 12
    entry = next(c for c in index["cases"] if c["id"] == "tp_gemm_d3q19_step_ad")
    assert entry["status"] == "experimental"
    # The index is regenerated from the case specs on disk; the two counts must
    # be consistent with the total number of cases.
    assert sum(index["status_counts"].values()) == index["case_count"]
