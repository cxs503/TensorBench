"""Tests for the TP-CI-ARCH-MATRIX case spec, workload contract and case index."""
from __future__ import annotations

import importlib.util
import json
from collections import Counter
import shutil
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = REPO_ROOT / "benchmarks" / "cases" / "tp_ci_arch_matrix"
CASES_DIR = REPO_ROOT / "benchmarks" / "cases"
INDEX_PATH = CASES_DIR / "index.json"
SPEC_PATH = CASE_DIR / "spec.json"
RESULT_SCHEMA = REPO_ROOT / "schemas" / "benchmark-result.schema.json"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WORKLOAD = _load_module("tp_ci_arch_matrix_workload", CASE_DIR / "workload.py")
BUILD_INDEX = _load_module("tp_ci_build_index", CASES_DIR / "build_index.py")

REQUIRED_REPOS = ("TensorPhysics", "TensorLBM", "TensorFEM")
EXPECTED_KERNEL = {"x86-64": "avx2-kernel", "arm64": "sve-kernel"}


def _leg(repo: str, arch: str, *, commit: str | None = None, label: str = "run",
         tests_green: bool = True, actual: str | None = None, expected: str | None = None) -> dict:
    expected = expected or EXPECTED_KERNEL[arch]
    actual = actual if actual is not None else expected
    return {
        "repo": repo,
        "commit": commit or f"{(REQUIRED_REPOS.index(repo) + 1) if repo in REQUIRED_REPOS else 7}" * 12,
        "arch": arch,
        "tests_green": tests_green,
        "label": label,
        "kernel_path_probe": {"stencil5pt": actual},
        "kernel_path_expected": {"stencil5pt": expected},
    }


def _full_evidence(arches=("x86-64", "arm64")) -> dict:
    records = [_leg(repo, arch) for repo in REQUIRED_REPOS for arch in arches]
    return {"schema_version": "1.0.0", "records": records}


def _run_workload(tmp_path: Path, evidence: dict | None, monkeypatch) -> tuple[int, dict | None, dict | None, str]:
    evidence_path = tmp_path / "ci_evidence.json"
    if evidence is not None:
        evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
    metrics_path = tmp_path / "metrics.json"
    result_path = tmp_path / "result.json"
    import io
    import contextlib

    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
        code = WORKLOAD.main(
            [
                "--spec", str(SPEC_PATH),
                "--evidence", str(evidence_path),
                "--metrics", str(metrics_path),
                "--result", str(result_path),
            ]
        )
    metrics = json.loads(metrics_path.read_text())["metrics"] if metrics_path.is_file() else None
    result = json.loads(result_path.read_text()) if result_path.is_file() else None
    return code, metrics, result, stderr.getvalue()


def _assert_schema_valid(record: dict) -> None:
    schema = json.loads(RESULT_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(record)


# --- spec contract -----------------------------------------------------------------


def test_spec_respects_benchmark_contract_and_workload_contracts():
    from tensorbench.criteria import metric_contracts
    from tensorbench.runner import _validate_spec

    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    _validate_spec(spec)
    declared = metric_contracts(spec)
    assert set(declared) == {
        "architectures_green",
        "kernel_path_asserted",
        "case_index_complete",
        "repositories_green",
    }
    assert spec["benchmark"]["status"] in {"proposed", "experimental", "validated", "deprecated"}
    assert spec["status"] == "experimental"
    assert spec["anchor"]["case_id"] == "TP-CI-ARCH-MATRIX"
    assert spec["anchor"]["anchor_id"] == "W1P-AG-10S"
    criteria = {c["criterion_id"]: c for c in spec["acceptance"]["criteria"]}
    assert criteria["two_architectures_green"]["comparator"] == ">="
    assert criteria["two_architectures_green"]["threshold"] == 2
    assert criteria["kernel_path_asserted_on_target"]["metric"] == "kernel_path_asserted"
    assert criteria["case_index_complete"]["metric"] == "case_index_complete"
    assert criteria["three_repositories_green"]["threshold"] == 3
    assert "AG-10" in spec["acceptance"]["reference"]["source"]
    assert spec["workload"]["configuration"]["required_repositories"] == list(REQUIRED_REPOS)


def test_registered_case_has_real_artifacts():
    """The case is registered as experimental with real result artifacts."""
    assert (CASE_DIR / "result.json").exists()
    result = json.loads((CASE_DIR / "result.json").read_text(encoding="utf-8"))
    _assert_schema_valid(result)
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    assert len(result["acceptance"]["criteria"]) == len(spec["acceptance"]["criteria"])
    for criterion in result["acceptance"]["criteria"]:
        assert criterion["state"] in {"passed", "failed"}
    assert (CASE_DIR / "pinned.json").exists()
    json.loads((CASE_DIR / "pinned.json").read_text(encoding="utf-8"))
    assert (CASE_DIR / "evidence" / "ci_evidence.json").exists()


def test_missing_evidence_exits_not_runnable(tmp_path, monkeypatch):
    code, metrics, result, err = _run_workload(tmp_path, None, monkeypatch)
    assert code == WORKLOAD.EXIT_NOT_RUNNABLE
    assert "NOT-RUNNABLE" in err and "pending" in err
    assert metrics is None and result is None


# --- workload evaluation -----------------------------------------------------------


def test_valid_two_arch_evidence_passes_all_criteria(tmp_path, monkeypatch):
    code, metrics, result, _ = _run_workload(tmp_path, _full_evidence(), monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["architectures_green"] == 2.0
    assert metrics["kernel_path_asserted"] == 1.0
    assert metrics["repositories_green"] == 3.0
    assert metrics["case_index_complete"] == 1.0
    _assert_schema_valid(result)
    assert result["acceptance"]["status"] == "passed"
    assert result["validation"]["correctness"] == "passed"


def test_single_architecture_evidence_does_not_pass(tmp_path, monkeypatch):
    code, metrics, result, _ = _run_workload(tmp_path, _full_evidence(arches=("x86-64",)), monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["architectures_green"] == 1.0
    assert metrics["repositories_green"] == 0.0
    assert result["acceptance"]["status"] == "failed"
    states = {c["criterion_id"]: c["state"] for c in result["acceptance"]["criteria"]}
    assert states["two_architectures_green"] == "failed"
    assert states["three_repositories_green"] == "failed"
    _assert_schema_valid(result)


def test_fallback_probe_fails_even_when_expected_is_fallback(tmp_path, monkeypatch):
    evidence = {"schema_version": "1.0.0", "records": []}
    for repo in REQUIRED_REPOS:
        for arch in ("x86-64", "arm64"):
            evidence["records"].append(
                _leg(repo, arch, actual="scalar", expected="scalar")
            )
    code, metrics, result, _ = _run_workload(tmp_path, evidence, monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["kernel_path_asserted"] == 0.0
    assert metrics["architectures_green"] == 0.0
    states = {c["criterion_id"]: c["state"] for c in result["acceptance"]["criteria"]}
    assert states["kernel_path_asserted_on_target"] == "failed"


def test_probe_mismatch_marks_kernel_path_not_asserted(tmp_path, monkeypatch):
    evidence = _full_evidence()
    evidence["records"][1]["kernel_path_probe"]["stencil5pt"] = "scalar-kernel"
    code, metrics, result, _ = _run_workload(tmp_path, evidence, monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["kernel_path_asserted"] == 0.0
    assert result["acceptance"]["status"] == "failed"


def test_compile_only_leg_does_not_count_as_green_architecture(tmp_path, monkeypatch):
    records = []
    for repo in REQUIRED_REPOS:
        records.append(_leg(repo, "x86-64"))
        compile_leg = _leg(repo, "arm64")
        compile_leg["label"] = "compile-only"
        records.append(compile_leg)
    code, metrics, result, _ = _run_workload(tmp_path, {"records": records}, monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["architectures_green"] == 1.0
    assert metrics["kernel_path_asserted"] == 1.0
    assert result["acceptance"]["status"] == "failed"


def test_failed_test_leg_is_not_green(tmp_path, monkeypatch):
    evidence = _full_evidence()
    evidence["records"][0]["tests_green"] = False
    code, metrics, _, _ = _run_workload(tmp_path, evidence, monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["architectures_green"] == 1.0
    assert metrics["repositories_green"] == 2.0


def test_inconsistent_commit_per_repository_is_not_counted(tmp_path, monkeypatch):
    evidence = _full_evidence()
    for record in evidence["records"]:
        if record["repo"] == "TensorLBM" and record["arch"] == "arm64":
            record["commit"] = "ffeeddccbbaa"
    code, metrics, result, _ = _run_workload(tmp_path, evidence, monkeypatch)
    assert code == WORKLOAD.EXIT_OK
    assert metrics["architectures_green"] == 0.0
    assert metrics["repositories_green"] == 2.0
    assert "TensorLBM" in result["provenance"]["evidence_details"]["inconsistent_pins"]


def test_structural_evidence_violations_exit_invalid(tmp_path, monkeypatch):
    evidence = _full_evidence()
    del evidence["records"][0]["kernel_path_expected"]
    code, metrics, result, err = _run_workload(tmp_path, evidence, monkeypatch)
    assert code == WORKLOAD.EXIT_INVALID_EVIDENCE
    assert "INVALID EVIDENCE" in err
    assert metrics is None and result is None


def test_duplicate_legs_are_rejected_as_structural_error():
    evidence = _full_evidence()
    evidence["records"].append(_leg("TensorPhysics", "x86-64"))
    errors = WORKLOAD.validate_evidence(evidence, ("run", "compile-only"))
    assert any("duplicates an existing leg" in e for e in errors)


def test_probe_passes_helper_reports_fallback_token():
    record = _leg("TensorPhysics", "x86-64", actual="generic-avx2", expected="generic-avx2")
    ok, reasons = WORKLOAD.probe_passes(record, WORKLOAD.DEFAULT_FALLBACK_TOKENS)
    assert not ok
    assert any("fallback path" in reason for reason in reasons)


# --- case index --------------------------------------------------------------------


def test_committed_index_matches_fresh_build_and_covers_every_case():
    committed = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    assert committed == BUILD_INDEX.build_index(CASES_DIR)
    spec_dirs = sorted(p.parent.name for p in CASES_DIR.glob("*/spec.json"))
    assert committed["case_count"] == len(spec_dirs) == len(committed["cases"])
    assert sorted(entry["directory"] for entry in committed["cases"]) == spec_dirs


def test_index_entry_fields_and_status_distribution():
    committed = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    by_id = {entry["id"]: entry for entry in committed["cases"]}
    assert "TP-CI-ARCH-MATRIX" in by_id
    our = by_id["TP-CI-ARCH-MATRIX"]
    assert our["anchor"] == {
        "anchor_id": "W1P-AG-10S",
        "agenda_item": "AG-10",
        "case_id": "TP-CI-ARCH-MATRIX",
        "target_repo": "TensorPhysics",
    }
    assert our["status"] == "experimental"
    assert our["metrics"] == [
        "architectures_green",
        "kernel_path_asserted",
        "case_index_complete",
        "repositories_green",
    ]
    for entry in committed["cases"]:
        for key in ("id", "anchor", "status", "metrics"):
            assert key in entry
        assert isinstance(entry["metrics"], list) and entry["metrics"]
    expected_status_counts = dict(
        sorted(Counter(entry["status"] for entry in committed["cases"]).items())
    )
    assert committed["status_counts"] == expected_status_counts


def test_build_index_on_synthetic_cases(tmp_path):
    cases = tmp_path / "cases"
    for name, payload in {
        "alpha": {"benchmark": {"benchmark_id": "x.alpha", "status": "experimental"},
                  "metrics": [{"name": "m1"}]},
        "beta": {"benchmark": {"benchmark_id": "x.beta", "status": "proposed"},
                 "status": "pending",
                 "anchor": {"anchor_id": "A-1", "agenda_item": "AG-9", "case_id": "BETA"},
                 "metrics": [{"name": "m1"}, {"name": "m2"}]},
    }.items():
        (cases / name).mkdir(parents=True)
        (cases / name / "spec.json").write_text(json.dumps(payload), encoding="utf-8")
    index = BUILD_INDEX.build_index(cases)
    assert [e["id"] for e in index["cases"]] == ["alpha", "BETA"]
    assert index["status_counts"] == {"experimental": 1, "pending": 1}
    assert index["cases"][1]["anchor"]["agenda_item"] == "AG-9"
    assert index["cases"][0]["anchor"] is None
    assert index["cases"][1]["status_source"] == "spec.status"


def test_build_index_rejects_duplicate_ids(tmp_path):
    cases = tmp_path / "cases"
    for name in ("a", "b"):
        (cases / name).mkdir(parents=True)
        (cases / name / "spec.json").write_text(
            json.dumps({"benchmark": {"status": "proposed"},
                        "anchor": {"case_id": "SAME"}, "metrics": []}),
            encoding="utf-8",
        )
    with pytest.raises(ValueError, match="duplicate case ids"):
        BUILD_INDEX.build_index(cases)


def test_check_mode_detects_stale_index(tmp_path):
    output = tmp_path / "index.json"
    assert BUILD_INDEX.main(["--cases-dir", str(CASES_DIR), "--output", str(output)]) == 0
    assert BUILD_INDEX.main(["--cases-dir", str(CASES_DIR), "--output", str(output), "--check"]) == 0
    output.write_text('{"cases": []}\n', encoding="utf-8")
    assert BUILD_INDEX.main(["--cases-dir", str(CASES_DIR), "--output", str(output), "--check"]) == 1


def test_stale_index_sets_case_index_incomplete(tmp_path):
    root = tmp_path / "repo"
    cases = root / "benchmarks" / "cases"
    (cases / "demo").mkdir(parents=True)
    shutil.copy(CASES_DIR / "build_index.py", cases / "build_index.py")
    (cases / "demo" / "spec.json").write_text(
        json.dumps({"benchmark": {"benchmark_id": "d", "status": "pending"},
                    "anchor": {"case_id": "DEMO"}, "metrics": [{"name": "m"}]}),
        encoding="utf-8",
    )
    (cases / "index.json").write_text(
        json.dumps({"schema_version": "1.0.0", "cases": []}), encoding="utf-8"
    )
    config = {
        "required_repositories": ["R1"],
        "min_architectures": 1,
        "allowed_labels": ["run", "compile-only"],
        "fallback_path_tokens": ["scalar"],
        "cases_dir": "benchmarks/cases",
        "index_file": "benchmarks/cases/index.json",
    }
    evidence = {"records": [_leg("R1", "x86-64")]}
    evaluation = WORKLOAD.evaluate(evidence, config, root)
    assert evaluation["metrics"]["case_index_complete"] == 0.0
    assert evaluation["details"]["case_index"]["complete"] is False
    # regenerate and re-evaluate: the index is now complete
    (cases / "index.json").write_text(
        BUILD_INDEX.render(BUILD_INDEX.build_index(cases)), encoding="utf-8"
    )
    evaluation = WORKLOAD.evaluate(evidence, config, root)
    assert evaluation["metrics"]["case_index_complete"] == 1.0
