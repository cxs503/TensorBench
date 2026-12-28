"""Environment recording contract: device + precision fields, probed not guessed.

``docs/BENCHMARK_SPEC.md`` section 5 requires the device (model, count, memory)
and the precision mode to be recorded, and requires unknown values to be
marked unknown rather than guessed. These tests stub the probes (the probe is
host-dependent); the benchmark results themselves are never mocked.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import jsonschema

from tensorbench import runner
from tensorbench.runner import (
    UNKNOWN,
    _detect_precision_mode,
    _probe_device,
    run_benchmark,
)

SCHEMA = json.loads(
    (Path(__file__).parents[1] / "schemas" / "benchmark-result.schema.json").read_text(
        encoding="utf-8"
    )
)

DEVICE_KEYS = {
    "device_type",
    "device_model",
    "device_count",
    "device_memory_mb",
    "device_probe",
    "precision_mode",
}


class _Props:
    def __init__(self, name, total_memory):
        self.name = name
        self.total_memory = total_memory


def _fake_torch(monkeypatch, *, available, count=None, props=None, is_available_exc=None,
                props_exc=None):
    """Install a stub ``torch`` module exposing only the CUDA surface probed."""
    module = types.ModuleType("torch")

    class _Cuda:
        @staticmethod
        def is_available():
            if is_available_exc is not None:
                raise is_available_exc
            return available

        @staticmethod
        def device_count():
            if count is None:
                raise RuntimeError("count unavailable")
            return count

        @staticmethod
        def get_device_properties(index):
            if props_exc is not None:
                raise props_exc
            assert index == 0
            return props

    module.cuda = _Cuda()
    monkeypatch.setitem(sys.modules, "torch", module)
    return module


def test_probe_reports_gpu_when_cuda_runtime_exposes_one(monkeypatch):
    _fake_torch(
        monkeypatch,
        available=True,
        count=2,
        props=_Props("TEST-ACCEL-X", 40 * 1024 ** 3),
    )
    info = _probe_device()
    assert set(info) == {"device_type", "device_model", "device_count",
                         "device_memory_mb", "device_probe"}
    assert info["device_type"] == "gpu"
    assert info["device_model"] == "TEST-ACCEL-X"
    assert info["device_count"] == 2
    assert info["device_memory_mb"] == 40 * 1024
    assert info["device_probe"] == "torch_cuda"


def test_probe_reports_unknown_for_unobservable_gpu_attributes(monkeypatch):
    _fake_torch(monkeypatch, available=True, count=None, props_exc=RuntimeError("no props"))
    info = _probe_device()
    assert info["device_type"] == "gpu"
    assert info["device_model"] == UNKNOWN
    assert info["device_count"] == UNKNOWN
    assert info["device_memory_mb"] == UNKNOWN
    assert info["device_probe"] == "torch_cuda"


def test_probe_falls_back_to_cpu_when_cuda_is_unavailable(monkeypatch):
    _fake_torch(monkeypatch, available=False)
    info = _probe_device()
    assert info["device_type"] == "cpu"
    assert info["device_count"] == 1
    assert info["device_memory_mb"] == UNKNOWN
    assert info["device_probe"] == "torch_cpu_only"


def test_probe_never_raises_when_cuda_probe_fails(monkeypatch):
    _fake_torch(monkeypatch, available=True, is_available_exc=RuntimeError("driver boom"))
    info = _probe_device()
    assert info["device_type"] == "cpu"
    assert info["device_model"] == UNKNOWN or isinstance(info["device_model"], str)
    assert info["device_memory_mb"] == UNKNOWN
    assert info["device_probe"] == "torch_cuda_probe_failed"


def test_probe_never_raises_when_torch_is_absent(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)  # `import torch` raises ImportError
    info = _probe_device()
    assert info["device_type"] == "cpu"
    assert info["device_memory_mb"] == UNKNOWN
    assert info["device_probe"] == "torch_unavailable"


def test_precision_mode_uses_declared_value_or_unknown():
    assert _detect_precision_mode({"precision": "float64"}) == "float64"
    assert _detect_precision_mode({}) == UNKNOWN
    assert _detect_precision_mode({"precision": "  "}) == UNKNOWN
    assert _detect_precision_mode({"precision": 64}) == UNKNOWN


def _spec(command, precision=None, timeout=10):
    workload = {
        "workload_id": "env-probe",
        "version": "1.0.0",
        "command": command,
    }
    if precision is not None:
        workload["precision"] = precision
    return {
        "benchmark": {"benchmark_id": "test.env", "version": "1.0.0"},
        "workload": workload,
        "execution": {"timeout_seconds": timeout},
    }


def test_result_records_device_and_precision_fields(tmp_path, monkeypatch):
    _fake_torch(monkeypatch, available=True, count=1, props=_Props("TEST-ACCEL-X", 8 * 1024 ** 3))
    result = run_benchmark(
        _spec([sys.executable, "-c", "print('hi')"], precision="float64"), tmp_path
    )
    env = result["environment"]
    assert DEVICE_KEYS <= set(env)
    assert env["device_type"] == "gpu"
    assert env["device_model"] == "TEST-ACCEL-X"
    assert env["device_count"] == 1
    assert env["device_memory_mb"] == 8 * 1024
    assert env["precision_mode"] == "float64"
    # pre-existing environment keys are unchanged
    assert {"os", "architecture", "cpu", "cpu_cores", "runtime", "precision"} <= set(env)
    assert env["precision"] == "float64"
    assert env["runtime"] == {"python": env["runtime"]["python"]}

    persisted = json.loads(next(tmp_path.glob("*.result.json")).read_text(encoding="utf-8"))
    assert persisted["environment"] == env
    jsonschema.validate(persisted, SCHEMA)


def test_undeclared_precision_is_recorded_as_unknown(tmp_path, monkeypatch):
    _fake_torch(monkeypatch, available=False)
    result = run_benchmark(_spec([sys.executable, "-c", "print('hi')"]), tmp_path)
    assert result["environment"]["precision"] == "not_declared"
    assert result["environment"]["precision_mode"] == UNKNOWN
    assert result["environment"]["device_type"] == "cpu"
    jsonschema.validate(result, SCHEMA)


def test_legacy_result_without_device_fields_still_validates(tmp_path):
    """Old 1.1.0 results (no device keys) remain schema-valid: fields are optional."""
    result = run_benchmark(_spec([sys.executable, "-c", "print('hi')"]), tmp_path)
    legacy = json.loads(json.dumps(result))
    legacy["schema_version"] = "1.1.0"
    for key in DEVICE_KEYS:
        legacy["environment"].pop(key, None)
    assert not (DEVICE_KEYS & set(legacy["environment"]))
    jsonschema.validate(legacy, SCHEMA)


def test_probe_constants_stay_generic():
    """device_type is a class, never a vendor/model string."""
    assert runner.UNKNOWN == "unknown"
    info = _probe_device()
    assert info["device_type"] in {"cpu", "gpu", UNKNOWN}
