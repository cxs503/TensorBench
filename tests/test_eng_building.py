from __future__ import annotations

import json
import math
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
BUILDING = ROOT / "engineering" / "building"


def _load(name: str) -> dict:
    return json.loads((BUILDING / name).read_text(encoding="utf-8"))


def _flatten_targets(acceptance: dict) -> list[dict]:
    return [target for group in acceptance["targets"].values() for target in group]


def _reference_map(references: dict) -> dict[str, dict]:
    return {item["id"]: item for item in references["references"]}


def test_acceptance_targets_are_quantitative_and_reference_backed() -> None:
    acceptance = _load("acceptance.json")
    references = _reference_map(_load("references.json"))

    assert acceptance["pre_registered"] is True
    assert acceptance["change_policy"]
    targets = _flatten_targets(acceptance)
    assert len(targets) >= 10
    assert len({target["id"] for target in targets}) == len(targets)

    for target in targets:
        assert target["comparator"] in {"<=", ">=", "=", "<", ">"}
        assert isinstance(target["condition"], (int, float))
        assert math.isfinite(target["condition"])
        assert target["reference"] in references
        assert target["metric"]
        assert target["quantity"]
        assert target["basis"]
        assert target["blocking"] is True


def test_references_have_qualification_and_allowed_use() -> None:
    references = _load("references.json")
    assert references["pre_registered"] is True

    for reference in references["references"]:
        assert reference["id"]
        assert reference["quantity"]
        assert "value" in reference
        assert reference["unit"]
        assert reference["source"]["type"]
        assert reference["source"]["locator"]
        assert reference["caliber"]
        qualification = reference["qualification"]
        assert qualification["level"]
        assert qualification["source_type"]
        assert qualification["uncertainty"]
        assert qualification["independent_review_required"] is True
        assert qualification["not_proof_of"]
        assert reference["allowed_use"]


def test_defects_map_to_registered_targets_and_are_ranked() -> None:
    acceptance = _load("acceptance.json")
    defects = _load("defects.json")
    target_ids = {target["id"] for target in _flatten_targets(acceptance)}

    assert len(defects["defects"]) >= 5
    assert [item["rank"] for item in defects["defects"]] == list(
        range(1, len(defects["defects"]) + 1)
    )
    for defect in defects["defects"]:
        assert defect["id"]
        assert defect["impact"]
        assert defect["evidence"]
        assert defect["status"] in {"open", "diagnosed", "fixed-pending-verification", "closed"}
        assert defect["target_ids"]
        assert set(defect["target_ids"]).issubset(target_ids)


def test_round_one_has_falsifiable_hypotheses_and_independent_family() -> None:
    round_one = _load("rounds/ROUND_01.json")
    acceptance = _load("acceptance.json")
    acceptance_targets = {target["id"]: target for target in _flatten_targets(acceptance)}

    assert round_one["round"] == 1
    assert len(round_one["hypothesis"]) >= 2
    for hypothesis in round_one["hypothesis"]:
        assert hypothesis["statement"]
        assert hypothesis["falsified_if"]

    verification = round_one["verification"]
    assert verification["development_model_family"] != verification["verification_model_family"]
    assert verification["families_must_differ"] is True
    assert verification["blind"] is True
    assert verification["may_modify_targets"] is False
    assert verification["may_modify_references"] is False
    assert verification["may_modify_solver_code"] is False

    for target in round_one["targets"]:
        registered = acceptance_targets[target["id"]]
        assert target["comparator"] == registered["comparator"]
        assert target["condition"] == registered["condition"]
        assert target["reference"] == registered["reference"]


def test_round_one_reference_values_recompute_from_inputs() -> None:
    references = _reference_map(_load("references.json"))
    case = references["REF-R1-CASE"]["value"]

    weight = case["seismic_weight_N"]
    alpha_1 = case["alpha_1"]
    equivalent_weight = 0.85 * weight
    base_shear = alpha_1 * equivalent_weight

    height = case["height_m"]
    young_modulus = case["young_modulus_Pa"]
    side = case["column_section_m"][0]
    inertia = side**4 / 12.0
    stiffness = case["column_count"] * 12.0 * young_modulus * inertia / height**3
    displacement = base_shear / stiffness
    mass = weight / case["gravity_m_per_s2"]
    period = 2.0 * math.pi * math.sqrt(mass / stiffness)

    assert base_shear == pytest.approx(
        references["REF-R1-BASESHEAR"]["value"]["nominal"], rel=1e-14
    )
    assert displacement == pytest.approx(
        references["REF-R1-ROOF-DRIFT"]["value"]["nominal"], rel=1e-14
    )
    assert period == pytest.approx(
        references["REF-R1-PERIOD"]["value"]["nominal"], rel=1e-14
    )
    assert displacement / height <= references["REF-R1-DRIFT-LIMIT"]["value"]["nominal"]


def test_json_cross_references_are_closed() -> None:
    acceptance = _load("acceptance.json")
    references = _reference_map(_load("references.json"))
    defects = _load("defects.json")
    baseline = _load("baseline.json")
    round_one = _load("rounds/ROUND_01.json")

    target_ids = {target["id"] for target in _flatten_targets(acceptance)}
    assert all(target["reference"] in references for target in _flatten_targets(acceptance))
    assert all(
        set(defect["target_ids"]).issubset(target_ids) for defect in defects["defects"]
    )
    assert all(target["id"] in target_ids for target in round_one["targets"])

    baseline_ids = {entry["id"] for entry in baseline["entries"]}
    assert len(baseline_ids) == len(baseline["entries"])
    for entry in baseline["entries"]:
        assert entry["solver"]
        assert entry["capability"]
        assert entry["condition"]
        assert entry["evidence_grade"] in {
            "REAL",
            "MOCK",
            "STUB",
            "WITHHELD",
            "NOT_SUPPORTED",
        }
        if entry["level"] is not None:
            assert entry["level"] in {"L0", "L1", "L2", "L3", "L4", "L5"}
            assert entry["level"] in {"L0", "L1", "L2"} or entry["independent_verification"]
        assert entry["evidence"]


def test_safety_statement_is_present_in_card_and_machine_readable_files() -> None:
    charter = (BUILDING / "CHARTER.md").read_text(encoding="utf-8")
    assert "do not replace legally required professional review" in charter
    assert "not a construction approval" in charter

    for name in ["acceptance.json", "references.json", "baseline.json", "defects.json", "rounds/ROUND_01.json"]:
        payload = _load(name)
        assert payload["safety_statement"]
