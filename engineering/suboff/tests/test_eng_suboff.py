import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]


def load(name):
    return json.loads((ROOT / name).read_text())


def iter_sources(value):
    if isinstance(value, dict):
        if {"repository", "path", "commit", "sha256"} <= value.keys():
            yield value
        for child in value.values():
            yield from iter_sources(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_sources(child)


def numeric_leaves(value):
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [n for child in value.values() for n in numeric_leaves(child)]
    if isinstance(value, list):
        return [n for child in value for n in numeric_leaves(child)]
    return []


def test_all_json_artifacts_load():
    for name in [
        "references.json",
        "acceptance.json",
        "baseline.json",
        "defects.json",
        "rounds/ROUND_01.json",
        "rounds/ROUND_02.json",
    ]:
        assert isinstance(load(name), dict)


def test_acceptance_targets_are_quantitative_and_independent():
    acceptance = load("acceptance.json")
    assert acceptance["status"] == "preregistered"
    assert acceptance["targets"]
    for target in acceptance["targets"]:
        assert target["comparator"]
        assert isinstance(target["condition"], dict) and target["condition"]
        assert target["reference"]
        assert target["threshold"] is not None
        assert numeric_leaves(target["threshold"]), target["id"]
        assert target["dev_model_family"] != target["verification_model_family"]


def test_references_have_qualification_and_provenance():
    references = load("references.json")["references"]
    assert references
    for ref in references:
        assert ref["qualification"]
        assert ref["allowed_use"]
        assert "Re_L" in ref
        sources = list(iter_sources(ref["source"]))
        assert sources, ref["id"]
        for source in sources:
            assert re.fullmatch(r"[0-9a-f]{40}", source["commit"]), ref["id"]
            assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"]), ref["id"]
            assert source["path"] and not source["path"].startswith("/")


def test_defects_map_to_targets_and_are_sorted_by_declared_impact():
    defects = load("defects.json")["defects"]
    target_ids = {t["id"] for t in load("acceptance.json")["targets"]}
    assert len(defects) >= 5
    assert len({d["id"] for d in defects}) == len(defects)
    for defect in defects:
        assert defect["impact"]
        assert defect["evidence"]
        assert defect["status"] in {"open", "diagnosed", "fixed-pending-verification", "closed"}
        assert defect["target_ids"]
        assert set(defect["target_ids"]) <= target_ids


def test_baseline_levels_and_unverified_ceiling():
    baseline = load("baseline.json")
    target_ids = {t["id"] for t in load("acceptance.json")["targets"]}
    assert baseline["entries"]
    for entry in baseline["entries"]:
        assert entry["level"] in {"L0", "L1", "L2", "L3", "L4", "L5"}
        assert entry["accuracy_target"] in target_ids
        assert entry["evidence"]
        if entry["verified_by"] is None:
            assert entry["level"] in {"L0", "L1", "L2"}
    assert "%" not in (ROOT / "baseline.md").read_text()


def test_rounds_contain_hypotheses_and_independent_verification():
    round1 = load("rounds/ROUND_01.json")
    round2 = load("rounds/ROUND_02.json")
    target_ids = {t["id"] for t in load("acceptance.json")["targets"]}
    defect_ids = {d["id"] for d in load("defects.json")["defects"]}
    for round_ in (round1, round2):
        assert round_["hypothesis"]
        assert set(round_["targets"]) <= target_ids
        assert round_["verification"]["dev_model_family"] != round_["verification"]["verification_model_family"]
        assert round_["verification"]["blind_to_dev_self_evaluation"] is True
    assert len(round2["hypotheses"]) >= 2
    for hypothesis in round2["hypotheses"]:
        assert hypothesis["statement"]
        assert hypothesis["falsified_if"]
        assert set(hypothesis["defect_ids"]) <= defect_ids


def test_cp19_is_report_only_until_reference_is_qualified():
    targets = {t["id"]: t for t in load("acceptance.json")["targets"]}
    cp = targets["SUBOFF-CP19-REPORT"]
    assert cp["kind"] == "reporting"
    assert cp["pass_fail"] is False
    assert cp["accuracy_gate_permitted"] is False
    assert cp["threshold"] == 6
    assert set(cp["condition"]["required_metrics"]) == {"relative_L2_norm", "rmse", "max_abs"}


def test_cross_file_references_are_self_consistent():
    reference_ids = {r["id"] for r in load("references.json")["references"]}
    target_ids = {t["id"] for t in load("acceptance.json")["targets"]}
    for target in load("acceptance.json")["targets"]:
        assert target["reference"] in reference_ids, target["id"]
        assert set(target.get("additional_references", [])) <= reference_ids, target["id"]
    for entry in load("baseline.json")["entries"]:
        assert entry["accuracy_target"] in target_ids
    for defect in load("defects.json")["defects"]:
        assert set(defect["target_ids"]) <= target_ids
    for name in ["rounds/ROUND_01.json", "rounds/ROUND_02.json"]:
        assert set(load(name)["targets"]) <= target_ids


def test_charter_has_required_scope_and_safety_language():
    text = (ROOT / "CHARTER.md").read_text()
    assert text.startswith("# Engineering acceptance card for the SUBOFF resistance scenario:")
    assert "wetted area" in text.lower()
    assert "frontal area" in text.lower()
    assert "do not subtract different reynolds numbers" in text.lower()
    assert "validation passed" in text.lower()
    assert "do not replace ship-class rules" in text.lower()


def test_no_absolute_filesystem_paths():
    for path in [p for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".md", ".json", ".py"}]:
        text = path.read_text()
        assert re.search(r"(?<![A-Za-z0-9])/[A-Za-z0-9_.-]+/", text) is None, path
