"""The dual-device stencil case: spec contract, workload accuracy, record sanity.

The workload itself is executed for real (no mocked metrics); only the device
probe is host-dependent, so the tests assert on the CPU path that any host can
run and check the committed accelerator record for the fields the task requires.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).parents[1]
CASE = ROOT / "benchmarks" / "cases" / "stencil2d5pt"
WORKLOAD = CASE / "stencil2d5pt_torch.py"
SCHEMA = json.loads((ROOT / "schemas" / "benchmark-result.schema.json").read_text(encoding="utf-8"))
REFERENCE_ERROR = 1.7365028985305564e-05  # benchmarks/reference/stencil2d5pt, n=96, steps=400


def _metrics(out: Path, *extra: str) -> dict:
    # The workload imports torch at top level; torch is an optional
    # dependency absent from the CI unit-test environment.
    try:
        import torch  # noqa: F401
    except ImportError:
        pytest.skip("stencil2d5pt workload needs torch (optional dependency)")
    subprocess.run(
        [sys.executable, str(WORKLOAD), "--backend", "cpu", "--warmup-sweeps", "2",
         "--out", str(out), *extra],
        check=True, capture_output=True, text=True, timeout=300,
    )
    return json.loads(out.read_text(encoding="utf-8"))["metrics"]


def test_spec_preregisters_the_analytic_criterion():
    spec = json.loads((CASE / "spec.json").read_text(encoding="utf-8"))
    criteria = {c["criterion_id"]: c for c in spec["acceptance"]["criteria"]}
    main = criteria["max_rel_error_vs_analytic"]
    assert main["metric"] == "max_rel_error"
    assert main["comparator"] == "<=" and main["threshold"] == pytest.approx(3.0e-3)
    reference = spec["acceptance"]["reference"]
    assert reference["kind"] == "analytic"
    # the reference is the closed-form expression, not a single hard-coded number
    assert "exp(-2*alpha*k^2*t)" in reference["source"]
    assert "sin(k*x)" in reference["source"]
    assert spec["workload"]["precision"] == "float64"
    assert spec["protocol"]["repetitions"] >= 3
    names = {m["name"] for m in spec["metrics"]}
    assert {"max_rel_error", "sweep_seconds", "throughput_mlups", "backend_cuda"} <= names


def test_workload_reproduces_reference_error(tmp_path):
    metrics = _metrics(tmp_path / "m.json")
    assert metrics["max_rel_error"] == pytest.approx(REFERENCE_ERROR, rel=1e-6)
    assert metrics["max_rel_error"] <= 3.0e-3
    assert metrics["l2_rel_error"] <= 3.0e-3
    assert metrics["conservation_drift"] <= 1e-9
    assert metrics["diffusion_number"] == pytest.approx(0.1)
    assert metrics["backend_cuda"] == 0.0
    assert metrics["throughput_mlups"] > 0


def test_warmup_sweeps_do_not_contaminate_the_measured_field(tmp_path):
    """Warm-up sweeps are executed but must not advance the compared field."""
    with_warmup = _metrics(tmp_path / "w.json", "--warmup-sweeps", "5")
    assert with_warmup["max_rel_error"] == pytest.approx(REFERENCE_ERROR, rel=1e-6)


@pytest.mark.parametrize("name,expected_cuda", [("cpu.result.json", 0.0), ("gpu.result.json", 1.0)])
def test_committed_records_are_complete_and_pass(name, expected_cuda):
    record = json.loads((CASE / name).read_text(encoding="utf-8"))
    jsonschema.validate(record, SCHEMA)
    env = record["environment"]
    assert {"device_type", "device_model", "device_count", "device_memory_mb",
            "device_probe", "precision_mode"} <= set(env)
    assert env["precision_mode"] == "float64"
    assert env["device_count"] in (1, "unknown")
    assert env["device_memory_mb"] == "unknown" or isinstance(env["device_memory_mb"], int)
    metrics = {m["name"]: m for m in record["metrics"]}
    assert metrics["max_rel_error"]["value"] == pytest.approx(REFERENCE_ERROR, rel=1e-6)
    assert metrics["backend_cuda"]["value"] == expected_cuda
    assert len(metrics["sweep_seconds"]["samples"]) == 3
    assert record["acceptance"]["status"] == "passed"
    assert record["execution"]["status"] == "success"


def test_committed_records_share_one_spec_and_agree_on_accuracy():
    cpu = json.loads((CASE / "cpu.result.json").read_text(encoding="utf-8"))
    gpu = json.loads((CASE / "gpu.result.json").read_text(encoding="utf-8"))
    assert cpu["provenance"]["spec_sha256"] == gpu["provenance"]["spec_sha256"]
    assert cpu["environment"]["device_type"] == "cpu"
    assert gpu["environment"]["device_type"] == "gpu"
    cpu_err = {m["name"]: m["value"] for m in cpu["metrics"]}["max_rel_error"]
    gpu_err = {m["name"]: m["value"] for m in gpu["metrics"]}["max_rel_error"]
    assert cpu_err == pytest.approx(gpu_err, rel=1e-9)
