"""Case-spec tests for TP-AD-SUBOFF-CT-GEOM-GRAD (agenda AG-02, review option A).

The case is spec-time (status ``pending``): the workload is delivered by the
TensorPhysics implementation ticket, so these tests assert the specification
itself — that it validates against the current spec contract, that the FP32
sub-criterion carries an explicit machine-readable reference (the review fix),
and that no result file exists yet (no mock results).
"""
from __future__ import annotations

import json
from pathlib import Path

from tensorbench.runner import validate_spec

ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "benchmarks" / "cases" / "tp_ad_suboff_ct_geom_grad"
SPEC_PATH = CASE_DIR / "spec.json"

SEVEN_PARAMS = [
    "r_over_l",
    "sail_scale",
    "fin_scale",
    "l_over_d_mult",
    "nose_len_mult",
    "stern_len_mult",
    "sail_x_mult",
]


def _spec() -> dict:
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def test_spec_validates_against_current_contract():
    spec = _spec()
    validate_spec(spec)
    assert spec["benchmark"]["case_id"] == "TP-AD-SUBOFF-CT-GEOM-GRAD"
    assert spec["benchmark"]["status"] == "pending"


def test_seven_shape_parameters_declared():
    spec = _spec()
    params = spec["workload"]["configuration"]["shape_parameters"]
    assert params == SEVEN_PARAMS


def test_fp32_reference_is_explicit_machine_readable():
    """The review fix: the FP32 sub-criterion must name its reference,
    comparator and step sizes as machine-readable fields (option A: the
    centred finite difference computed in FP64)."""
    spec = _spec()
    metrics = {m["name"]: m for m in spec["metrics"]}
    fp32 = metrics["grad_rel_error_fp32_vs_centred_fd_fp64"]
    assert fp32["comparator"] == "abs_rel_diff<="
    assert fp32["step_sizes"] == [0.01, 0.001]
    assert "computed in FP64" in fp32["reference"]
    # same step sizes as the FP64 criterion
    fp64 = metrics["grad_rel_error_fp64_vs_centred_fd"]
    assert fp32["step_sizes"] == fp64["step_sizes"]
    # the FP64 criterion is unchanged: reference 0, tolerance 0.01
    fp64_criteria = [
        c
        for c in spec["acceptance"]["criteria"]
        if c["metric"] == "grad_rel_error_fp64_vs_centred_fd"
    ]
    assert len(fp64_criteria) == 3
    assert all(c["comparator"] == "<=" and c["threshold"] == 0.01 for c in fp64_criteria)
    # the FP32 criteria: tolerance 1e-3, one per solver scope
    fp32_criteria = [
        c
        for c in spec["acceptance"]["criteria"]
        if c["metric"] == "grad_rel_error_fp32_vs_centred_fd_fp64"
    ]
    assert len(fp32_criteria) == 3
    assert all(c["comparator"] == "<=" and c["threshold"] == 1e-3 for c in fp32_criteria)
    assert {c["scope"] for c in fp32_criteria} == {"lbm", "fem", "fvm"}


def test_informational_fp32_vs_fp64_cross_check_has_no_criterion():
    spec = _spec()
    metrics = {m["name"]: m for m in spec["metrics"]}
    info = metrics["grad_rel_diff_fp32_vs_fp64_same_run"]
    assert info["criterion"] == "informational_only"
    assert not any(
        c["metric"] == "grad_rel_diff_fp32_vs_fp64_same_run"
        for c in spec["acceptance"]["criteria"]
    )


def test_forward_field_and_geometry_gate_criteria():
    spec = _spec()
    criteria = spec["acceptance"]["criteria"]
    forward = [c for c in criteria if c["metric"] == "forward_field_rel_diff"]
    assert len(forward) == 3
    assert all(c["comparator"] == "<=" and c["threshold"] == 1e-12 for c in forward)
    gate = [c for c in criteria if c["metric"] == "geometry_gate_pass"]
    assert len(gate) == 1
    assert gate[0]["comparator"] == ">=" and gate[0]["threshold"] == 1.0


def test_no_result_file_until_workload_lands():
    """Pending case: no result.json may exist (no mock results)."""
    assert not (CASE_DIR / "result.json").exists()
    assert not (CASE_DIR / "results.json").exists()
