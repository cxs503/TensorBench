"""Tests for the adnum_wave1 case: local-AD tangent path and pre-registration."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

# torch and scipy are optional: they are not part of the ``.[test]`` extra, so
# the CI unit-test job (which installs only ``.[test]``) cannot import them.
# Skip this module at collection time per repo convention rather than failing
# collection for the whole suite.
try:
    torch = __import__("torch")
except ImportError:
    pytest.skip("adnum_wave1 case needs torch (optional dependency)", allow_module_level=True)
pytest.importorskip("scipy.sparse", reason="adnum_wave1 case needs scipy (optional dependency)")

os.environ.setdefault("PYTORCH_JIT", "0")

ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "benchmarks" / "cases" / "adnum_wave1"
REFERENCE_DIR = ROOT / "benchmarks" / "reference" / "adnum_wave1"
for path in (str(REFERENCE_DIR), str(CASE_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

import ad_local_jvp  # noqa: E402
import benchmark as reference_benchmark  # noqa: E402
from tensorbench.criteria import canonical_sha256  # noqa: E402


def test_local_ad_residual_matches_reference_residual():
    n, alpha = 63, 10.0
    h = 1.0 / (n + 1)
    residual_reference, _, _, _, _ = reference_benchmark.problem(n, alpha, "diffusion")
    source = -residual_reference(torch.zeros(n, dtype=torch.float64))
    probe = torch.linspace(-1.0, 1.0, n, dtype=torch.float64) * 0.4
    diff = torch.max(
        torch.abs(ad_local_jvp.residual_local(probe, alpha, h, source) - residual_reference(probe))
    )
    assert float(diff) == 0.0


def test_local_ad_tangent_matches_reference_jvp():
    n, alpha = 63, 10.0
    h = 1.0 / (n + 1)
    residual_reference, jacobian_reference, _, _, _ = reference_benchmark.problem(
        n, alpha, "diffusion"
    )
    probe = torch.linspace(-1.0, 1.0, n, dtype=torch.float64) * 0.3
    tangent = ad_local_jvp.assemble_local_ad_tangent(probe, alpha, h)

    analytic = jacobian_reference(probe)
    analytic_diff = float(
        np.linalg.norm((tangent - analytic).toarray()) / np.linalg.norm(analytic.toarray())
    )
    assert analytic_diff < 1e-12

    seed = torch.cos(torch.arange(n, dtype=torch.float64))
    reference = torch.func.jvp(residual_reference, (probe,), (seed,))[1].numpy()
    candidate = tangent @ seed.numpy()
    relative = float(np.linalg.norm(candidate - reference) / np.linalg.norm(reference))
    assert relative < 1e-6


def test_local_ad_solve_matches_reference_accuracy():
    n, alpha = 63, 10.0
    residual_reference, _, _, _, truth = reference_benchmark.problem(n, alpha, "diffusion")
    candidate = ad_local_jvp.solve_local_ad(n, alpha, residual_reference, truth)
    reference = reference_benchmark.solve(n, alpha, "diffusion", "analytic_jvp")

    assert candidate["converged"]
    assert candidate["residual"] < 1e-8
    assert reference["converged"] and reference["residual"] < 1e-8
    assert candidate["residual_mismatch_vs_reference"] == 0.0
    assert abs(candidate["relative_l2"] - reference["relative_l2"]) < 1e-10
    assert candidate["factorizations"] == candidate["iterations"]


def test_spec_preregisters_criteria_and_reference_baseline():
    spec = json.loads((CASE_DIR / "spec.json").read_text(encoding="utf-8"))
    baseline = json.loads((CASE_DIR / "spec_baseline.json").read_text(encoding="utf-8"))

    criteria = {c["criterion_id"]: c for c in spec["acceptance"]["criteria"]}
    assert set(criteria) == {"rms_residual_below_1e-8", "equal_accuracy_ratio_le_2"}
    assert criteria["rms_residual_below_1e-8"]["metric"] == "rms_residual"
    assert criteria["rms_residual_below_1e-8"]["comparator"] == "<"
    assert criteria["rms_residual_below_1e-8"]["threshold"] == 1e-8
    assert (
        criteria["equal_accuracy_ratio_le_2"]["metric"]
        == "time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"
    )
    assert criteria["equal_accuracy_ratio_le_2"]["comparator"] == "<="
    assert criteria["equal_accuracy_ratio_le_2"]["threshold"] == 2.0

    reference = spec["acceptance"]["reference"]
    assert reference["baseline_ratio_ad_jvp_over_normalized_fd_jvp"] == 5.257
    assert reference["reference_value"] == 1.0
    assert reference["tolerance"] == 1.0
    assert reference["manufactured_relative_l2_error"] == 7.36306e-05

    # The acceptance criteria were frozen before the optimised path was added.
    assert canonical_sha256(spec["acceptance"]["criteria"]) == canonical_sha256(
        baseline["acceptance"]["criteria"]
    )
    assert baseline["workload"]["configuration"]["ad_path"] == "reference_ad_jvp"
    assert spec["workload"]["configuration"]["ad_path"] == "local_ad_tangent_sparse_lu"

    declared = {m["name"] for m in spec["metrics"]}
    assert "time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp" in declared
    assert "rms_residual" in declared


def test_committed_results_encode_baseline_failure_and_final_pass():
    final = json.loads((CASE_DIR / "result.json").read_text(encoding="utf-8"))
    baseline = json.loads((CASE_DIR / "result_baseline.json").read_text(encoding="utf-8"))

    assert final["acceptance"]["status"] == "passed"
    assert final["provenance"]["criteria_sha256"] == baseline["provenance"]["criteria_sha256"]
    final_metrics = {m["name"]: m["value"] for m in final["metrics"]}
    baseline_metrics = {m["name"]: m["value"] for m in baseline["metrics"]}
    assert final_metrics["rms_residual"] < 1e-8
    assert final_metrics["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"] <= 2.0
    assert final_metrics["jvp_relative_difference_vs_reference_ad_jvp"] <= 1e-6
    assert final_metrics["manufactured_error_relative_deviation_vs_reference"] < 1e-5

    assert baseline["acceptance"]["status"] == "failed"
    assert baseline_metrics["rms_residual"] < 1e-8
    assert baseline_metrics["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"] > 2.0
