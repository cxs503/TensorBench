"""Tests for the TP-MIXED-VJP-GATE-L40L60 case spec, result and case index.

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
CASE_DIR = REPO_ROOT / "benchmarks" / "cases" / "tp_mixed_vjp_gate_l40l60"
CASES_DIR = REPO_ROOT / "benchmarks" / "cases"
INDEX_PATH = CASES_DIR / "index.json"
SPEC_PATH = CASE_DIR / "spec.json"
RESULT_PATH = CASE_DIR / "result.json"
RESULT_SCHEMA = REPO_ROOT / "schemas" / "benchmark-result.schema.json"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_spec_respects_benchmark_contract_and_workload_contracts():
    from tensorbench.runner import _validate_spec

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    _validate_spec(spec)

    assert spec["benchmark"]["status"] == "experimental"
    assert spec["benchmark"]["benchmark_id"] == "tensorbench.mixed_vjp.tp_mixed_vjp_gate_l40l60"
    assert spec["workload"]["command"]
    assert spec["protocol"]["repetitions"] == 5
    assert spec["protocol"]["warmup"] == 0

    # 12 criteria = 4 metrics x 3 scopes (l8 / l40 / l60).
    criteria = spec["acceptance"]["criteria"]
    assert len(criteria) == 12
    assert {c["criterion_id"] for c in criteria} == {
        "bf16_grad_fd_l8", "bf16_grad_fd_l40", "bf16_grad_fd_l60",
        "fp32_grad_fd_l8", "fp32_grad_fd_l40", "fp32_grad_fd_l60",
        "fp64_forward_l8", "fp64_forward_l40", "fp64_forward_l60",
        "negctl_rejected_l8", "negctl_rejected_l40", "negctl_rejected_l60",
    }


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
    assert result["implementation"]["revision"] == "e493dc95356a355514a0d32821a589ff84702d45"
    assert result["implementation"]["dirty"] is False
    assert result["workload"]["repetitions"] == 5

    # 12 criteria = 4 metrics x 3 scopes; 11 PASS / 1 FAIL (bf16 at L=40).
    assert result["acceptance"]["criteria_total"] == 12
    assert result["acceptance"]["criteria_passed"] == 11
    assert result["acceptance"]["status"] == "failed"

    failed = [c for c in result["acceptance"]["criteria"] if c["state"] == "failed"]
    assert len(failed) == 1
    assert failed[0]["criterion_id"] == "bf16_grad_fd_l40"
    assert failed[0]["metric"] == "grad_rel_error_bf16_vs_centred_fd"
    assert failed[0]["scope"] == "l40"
    assert failed[0]["value"] > 1e-2

    # The three FP64 forward criteria must be exactly 0.0 (the FP64 forward is
    # held fixed in every precision mode).
    for criterion in result["acceptance"]["criteria"]:
        if criterion["metric"] == "fp64_forward_diff":
            assert criterion["value"] == 0.0
            assert criterion["state"] == "passed"


def test_index_lists_case_as_experimental():
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    assert index["case_count"] == 12
    entry = next(c for c in index["cases"] if c["id"] == "TP-MIXED-VJP-GATE-L40L60")
    assert entry["status"] == "experimental"
    # The index is regenerated from the case specs on disk; the two counts must
    # be consistent with the total number of cases.
    assert sum(index["status_counts"].values()) == index["case_count"]
