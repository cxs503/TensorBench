from __future__ import annotations

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from tensorbench.maturity import load_schemas, validate, validate_scenario_baselines


def _validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _protocol_round() -> dict:
    return {
        "round": 1,
        "scenario": "synthetic",
        "hypothesis": "The synthetic residual decreases monotonically under refinement.",
        "targets": [
            {
                "metric": "residual",
                "comparator": "<=",
                "value": 0.01,
                "condition": "unit square",
                "acceptance_ref": "acceptance.json#residual",
            }
        ],
        "dev_repos": ["SyntheticRepo"],
        "compute_plan": {"workload": "one refinement run", "core_hours_limit": 1},
        "verification": {
            "dev_model_family": "development-family",
            "verification_model_family": "verification-family",
            "blind": True,
            "standard_ref": "acceptance.json and references.json",
        },
        "stop_rule": "Stop if the pre-registered residual gate fails.",
        "status": "planned",
        "created_at": "2026-01-01T00:00:00Z",
    }


def _protocol_defect() -> dict:
    return {
        "schema_version": "1.0",
        "defects": [
            {
                "id": "D01",
                "scenario": "synthetic",
                "impact": "Blocks the residual gate.",
                "evidence": [
                    {
                        "repo": "SyntheticRepo",
                        "path": "evidence/residual.json",
                        "sha256": "0" * 64,
                        "kind": "file",
                    }
                ],
                "status": "open",
            }
        ],
    }


def _ledger_entry() -> dict:
    return {
        "id": "SYNTHETIC-B01",
        "repo": "SyntheticRepo",
        "solver": "SyntheticRepo",
        "capability": "synthetic residual",
        "condition": "unit square",
        "precision": {"metric": "residual", "criterion": "residual <= 0.01"},
        "scenario": "synthetic",
        "level": "L1",
        "previous_level": None,
        "evidence": [
            {
                "repo": "SyntheticRepo",
                "path": "evidence/residual.json",
                "sha256": "0" * 64,
                "kind": "file",
            }
        ],
        "verified_by": None,
        "verified_at": None,
        "status": "claimed",
        "notes": "Synthetic schema-alignment fixture.",
    }


def _write_ledger(tmp_path: Path, entry: dict) -> tuple[Path, Path]:
    engineering = tmp_path / "engineering"
    engineering.mkdir()
    ledger = engineering / "maturity_ledger.json"
    ledger.write_text(
        json.dumps({"schema_version": "1.0", "updated_at": "2026-01-01T00:00:00Z", "entries": [entry]}) + "\n",
        encoding="utf-8",
    )
    return ledger, engineering


def test_round_schema_accepts_protocol_fields() -> None:
    schema = load_schemas()["round"]
    _validator(schema).validate(_protocol_round())


def test_round_schema_requires_created_at_and_standard_ref() -> None:
    validator = _validator(load_schemas()["round"])
    for missing in ("created_at", "standard_ref"):
        data = copy.deepcopy(_protocol_round())
        if missing == "standard_ref":
            del data["verification"][missing]
        else:
            del data[missing]
        assert list(validator.iter_errors(data)), missing


def test_defect_schema_requires_scenario() -> None:
    validator = _validator(load_schemas()["defect"])
    data = _protocol_defect()
    validator.validate(data)
    del data["defects"][0]["scenario"]
    assert list(validator.iter_errors(data))


def test_baseline_entry_without_stable_id_is_rejected(tmp_path: Path) -> None:
    engineering = tmp_path / "engineering"
    scenario = engineering / "synthetic"
    scenario.mkdir(parents=True)
    ledger = engineering / "maturity_ledger.json"
    ledger.write_text(json.dumps({"schema_version": "1.0", "entries": []}) + "\n", encoding="utf-8")
    (scenario / "baseline.json").write_text(
        json.dumps(
            {
                "scenario": "synthetic",
                "entries": [
                    {
                        "solver": "SyntheticRepo",
                        "capability": "synthetic residual",
                        "condition": "unit square",
                        "precision": "residual <= 0.01",
                        "level": "L1",
                        "status": "claimed",
                        "evidence": [],
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    errors = validate_scenario_baselines(ledger, engineering)
    assert any("stable id" in error for error in errors), errors


def test_missing_sibling_repository_is_a_warning(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TENSORBENCH_ECOSYSTEM_ROOT", str(tmp_path / "empty-ecosystem"))
    ledger, engineering = _write_ledger(tmp_path, _ledger_entry())
    report = validate(ledger, engineering, repo_roots={})
    assert report == []
    assert report.warning_count == 1
    assert "unverifiable locally" in report.warnings[0]


def test_existing_repository_with_missing_evidence_file_is_an_error(tmp_path: Path) -> None:
    repo = tmp_path / "SyntheticRepo"
    repo.mkdir()
    ledger, engineering = _write_ledger(tmp_path, _ledger_entry())
    report = validate(ledger, engineering, repo_roots={"SyntheticRepo": repo})
    assert any("evidence file does not exist" in error for error in report), report
