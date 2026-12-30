"""Integrity tests for the seakeeping engineering acceptance card.

These tests validate the frozen card, not solver accuracy. They require no
solver repository unless TENSOR_ECOSYSTEM_ROOT is supplied, in which case the
registered repository evidence hashes are also checked.
"""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
ECOSYSTEM_ROOT = os.environ.get("TENSOR_ECOSYSTEM_ROOT")

ALLOWED_LEVELS = {"L0", "L1", "L2", "L3", "L4", "L5"}
ALLOWED_DEFECT_STATUS = {"open", "diagnosed", "fixed-pending-verification", "closed"}
REQUIRED_TARGET_FIELDS = {
    "id",
    "group",
    "name",
    "statement",
    "metric",
    "comparator",
    "condition",
    "reference",
    "reference_qualification",
    "rationale",
    "status",
}
REQUIRED_REFERENCE_FIELDS = {
    "id",
    "quantity",
    "value",
    "unit",
    "source",
    "qualification",
    "convention",
    "allowed_use",
    "uncertainty",
}
REQUIRED_DEFECT_FIELDS = {"id", "title", "impact", "evidence", "status"}
TITLE = (
    "Engineering acceptance card for the ship seakeeping scenario: "
    "RAO amplitude/phase targets against tank data, maturity baseline and round plan (second attempt)"
)


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def iter_sources(value):
    if isinstance(value, dict):
        if {"repository", "path", "commit", "sha256"} <= value.keys():
            yield value
        elif {"kind", "url", "commit", "sha256"} <= value.keys():
            yield value
        for child in value.values():
            yield from iter_sources(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_sources(child)


def reference_ids(text):
    return set(re.findall(r"REF-[A-Z0-9-]+", text))


@pytest.fixture(scope="module")
def card():
    return {
        "acceptance": load("acceptance.json"),
        "references": load("references.json"),
        "baseline": load("baseline.json"),
        "defects": load("defects.json"),
        "round": load("rounds/ROUND_01.json"),
    }


def test_charter_has_exact_title_and_safety_statement():
    text = (ROOT / "CHARTER.md").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "# " + TITLE
    assert "do not replace legally required professional review" in text
    assert "may not be silently removed" in text


def test_acceptance_targets_are_fully_quantified(card):
    targets = card["acceptance"]["targets"]
    assert len(targets) >= 10
    for target in targets:
        assert REQUIRED_TARGET_FIELDS <= target.keys(), target["id"]
        assert target["comparator"].strip(), target["id"]
        assert target["condition"].strip(), target["id"]
        assert target["reference"].strip(), target["id"]
        assert target["rationale"].strip(), target["id"]
        assert target["status"] in {
            "pre-registered",
            "pre-registered-pending-reference",
        }
        if "gap" in target["reference_qualification"]:
            assert target["status"] == "pre-registered-pending-reference"


def test_acceptance_covers_required_seakeeping_gates(card):
    targets = {target["id"]: target for target in card["acceptance"]["targets"]}
    required = {
        "G0",
        "R1",
        "R2",
        "R3",
        "R4",
        "R5",
        "C1",
        "GEN1",
        "Q1",
        "Q2",
        "Q3",
        "P1",
    }
    assert required <= targets.keys()
    assert "amplitude_rms <= 0.10" in targets["R1"]["comparator"]
    assert "amplitude_max <= 0.20" in targets["R2"]["comparator"]
    assert "phase_rms_deg <= 15" in targets["R3"]["comparator"]
    assert "excluded_short_wave_rows = 0" in targets["R5"]["comparator"]
    assert "panel_levels >= 3" in targets["C1"]["comparator"]
    assert "Fr={0.20,0.40}" in targets["GEN1"]["condition"]
    assert "beta={180,135}" in targets["GEN1"]["condition"]
    assert "power_balance_residual <= 1e-4" in targets["Q3"]["comparator"]
    assert "rerun_max_rel_diff <= 1e-12" in targets["P1"]["comparator"]


def test_references_are_qualified_traceable_and_gap_safe(card):
    references = card["references"]["references"]
    assert len(references) >= 10
    ids = set()
    for ref in references:
        assert REQUIRED_REFERENCE_FIELDS <= ref.keys(), ref["id"]
        assert ref["id"] not in ids
        ids.add(ref["id"])
        assert ref["qualification"].strip()
        assert ref["convention"].strip()
        assert ref["uncertainty"].strip()
        assert isinstance(ref["allowed_use"], list) and ref["allowed_use"]
        assert "recalled literal" not in ref["qualification"].lower()
        if ref["qualification"] == "gap":
            assert ref["value"] is None
        for source in iter_sources(ref["source"]):
            assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"]), source
            assert re.fullmatch(r"[0-9a-f]{40}", source["commit"]), source


def test_target_references_exist_and_are_admissible(card):
    ref_ids = {ref["id"] for ref in card["references"]["references"]}
    refs = {ref["id"]: ref for ref in card["references"]["references"]}
    for target in card["acceptance"]["targets"]:
        used = reference_ids(target["reference"])
        assert used <= ref_ids, (target["id"], used - ref_ids)
        for rid in used:
            qualification = refs[rid]["qualification"]
            if target["status"] == "pre-registered":
                assert qualification not in {"gap", "nonqualifying-repository-artifact"}


def test_defects_map_to_targets_and_are_ranked(card):
    defects = card["defects"]["defects"]
    target_ids = {target["id"] for target in card["acceptance"]["targets"]}
    assert len(defects) >= 5
    for defect in defects:
        assert REQUIRED_DEFECT_FIELDS <= defect.keys(), defect["id"]
        assert defect["status"] in ALLOWED_DEFECT_STATUS
        assert defect["impact"]["target"] in target_ids
        assert set(defect["impact"].get("related_targets", [])) <= target_ids
        assert re.fullmatch(r"[0-9a-f]{64}", defect["evidence"]["sha256"])
    order = [defect["id"] for defect in defects]
    assert order.index("SEAKEEP-DEF-001") < order.index("SEAKEEP-DEF-006")


def test_round1_has_falsifiable_hypotheses_and_independent_verification(card):
    round1 = card["round"]
    assert round1["round"] == 1
    assert len(round1["hypotheses"]) >= 2
    target_ids = {target["id"] for target in card["acceptance"]["targets"]}
    for hypothesis in round1["hypotheses"]:
        for field in (
            "id",
            "statement",
            "falsifiable_prediction",
            "if_falsified",
            "discriminating_experiment",
            "targets",
        ):
            assert field in hypothesis, hypothesis["id"]
        assert re.search(r"<=|>=|<|>|improves|reduces", hypothesis["falsifiable_prediction"])
        assert set(hypothesis["targets"]) <= target_ids
    verification = round1["verification"]
    assert verification["development_model_family"] != verification["verification_model_family"]
    assert "blind" in verification["blind_review_rule"].lower()
    assert "BEM-to-BEM" in verification["independence_check"]
    assert "oblique" in round1["round_first_item"].lower()


def test_round1_budget_stop_rules_and_cross_file_consistency(card):
    round1 = card["round"]
    target_ids = {target["id"] for target in card["acceptance"]["targets"]}
    defect_ids = {defect["id"] for defect in card["defects"]["defects"]}
    assert set(round1["targets"]) <= target_ids
    assert set(round1["defects_addressed"]) <= defect_ids
    assert len(round1["stop_rules"]) >= 3
    assert round1["compute_plan"]["hard_cap_core_hours"] > 0
    assert round1["compute_plan"]["total_est_core_hours"] <= round1["compute_plan"]["hard_cap_core_hours"]
    for experiment in round1["experiments"]:
        assert set(experiment["targets"]) <= target_ids
        assert experiment["est_core_hours"] > 0


def test_baseline_levels_status_and_gaps(card):
    baseline = card["baseline"]
    for entry in baseline["entries"]:
        assert entry["level"] in ALLOWED_LEVELS
        assert entry["status"] in {"claimed", "verified"}
        if entry["status"] == "verified":
            assert entry["verified_by"]
        for source in iter_sources(entry["evidence"]):
            assert re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
    for gap in baseline["gaps"]:
        assert gap["level"] is None
        assert gap["note"].strip()
    assert {gap["id"] for gap in baseline["gaps"]} >= {
        "GAP-OBLIQUE-REFERENCE",
        "GAP-TENSORSHIP-DTMB",
        "GAP-TENSORVIZ",
        "GAP-L4-CLOSURE",
    }


def test_card_has_no_container_or_mission_leaks():
    files = [ROOT / "CHARTER.md", ROOT / "baseline.md", ROOT / "rounds" / "ROUND_01.md"]
    files += [ROOT / name for name in ("acceptance.json", "references.json", "baseline.json", "defects.json")]
    files += [ROOT / "rounds" / "ROUND_01.json"]
    forbidden = (
        r"/root/",
        r"/home/",
        r"tp-agent",
        r"tensor-ecosystem",
        r"\bm\d{4,}\b",
        r"\bcj\d+\b",
        r"\bp\d{3,}w\d",
    )
    for path in files:
        text = path.read_text(encoding="utf-8")
        for pattern in forbidden:
            assert re.search(pattern, text) is None, (path.name, pattern)


@pytest.mark.skipif(not ECOSYSTEM_ROOT, reason="TENSOR_ECOSYSTEM_ROOT not supplied")
def test_registered_repository_evidence_hashes(card):
    roots = {
        "TensorBEM": Path(ECOSYSTEM_ROOT) / "TensorBEM",
        "TensorShip": Path(ECOSYSTEM_ROOT) / "TensorShip",
        "TensorBench": REPO,
    }
    sources = []
    for ref in card["references"]["references"]:
        sources.extend(iter_sources(ref["source"]))
    for entry in card["baseline"]["entries"]:
        sources.extend(iter_sources(entry["evidence"]))
    for source in sources:
        repo = source.get("repository")
        if repo not in roots or "path" not in source:
            continue
        path = roots[repo] / source["path"]
        commit = source.get("commit")
        if commit:
            completed = subprocess.run(
                ["git", "-C", str(roots[repo]), "show", f"{commit}:{source['path']}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            assert completed.returncode == 0, (repo, source["path"], completed.stderr.decode())
            data = completed.stdout
        else:
            assert path.is_file(), path
            data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        assert digest == source["sha256"], (repo, source["path"], digest, source["sha256"])
