"""Tests for the engineering maturity acceptance and productivity tooling."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tensorbench.maturity import load_schemas, validate, validate_scenario_baselines  # noqa: E402
from tensorbench.productivity import compute_metrics  # noqa: E402

SCHEMA_DIR = ROOT / "schemas"


class MaturityValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "SyntheticRepo"
        self.repo.mkdir()
        self.engineering = self.root / "engineering"
        self.engineering.mkdir()
        self.evidence_path = self.repo / "evidence.txt"
        self.evidence_path.write_text("real synthetic evidence\n", encoding="utf-8")
        self.ledger_path = self.engineering / "maturity_ledger.json"
        self.repo_roots = {"SyntheticRepo": self.repo}

    def tearDown(self):
        self.tmp.cleanup()

    def evidence(self, path: str = "evidence.txt", digest: str | None = None):
        return {
            "repo": "SyntheticRepo",
            "path": path,
            "sha256": digest or hashlib.sha256((self.repo / path).read_bytes()).hexdigest(),
            "kind": "file",
        }

    def entry(self, level: str = "L1", evidence=None, **updates):
        item = {
            "id": "synthetic-capability",
            "repo": "SyntheticRepo",
            "solver": "SyntheticSolver",
            "capability": "synthetic invariant",
            "condition": "unit square, zero loading",
            "precision": {
                "metric": "invariant residual",
                "criterion": "relative residual <= 1e-12",
                "reference": "exact synthetic invariant",
                "deviation": "0.0%",
                "qualification": "analytical synthetic fixture",
            },
            "scenario": None,
            "level": level,
            "previous_level": None,
            "evidence": evidence if evidence is not None else [self.evidence()],
            "verified_by": None,
            "verified_at": None,
            "status": "claimed",
            "notes": "synthetic fixture",
        }
        item.update(updates)
        return item

    def baseline_entry(self, level="L1", evidence=None, **updates):
        item = {
            "id": "synthetic-b01",
            "solver": "SyntheticSolver",
            "capability": "synthetic invariant",
            "condition": "unit square, zero loading",
            "precision": "exact synthetic invariant",
            "level": level,
            "status": "claimed",
            "evidence": copy.deepcopy(evidence if evidence is not None else [self.evidence()]),
            "verified_by": None,
            "verified_at": None,
        }
        item.update(updates)
        return item

    def registered_baseline_entry(self, source, **updates):
        precision = source.get("precision")
        item = {
            "id": source["id"],
            "repo": "SyntheticRepo",
            "solver": source["solver"],
            "capability": source["capability"],
            "condition": source["condition"],
            "precision": {
                "metric": "gap" if source.get("level") is None else "invariant residual",
                "criterion": precision if isinstance(precision, str) else "relative residual <= 1e-12",
            },
            "scenario": "synthetic",
            "level": source.get("level"),
            "previous_level": None,
            "evidence": copy.deepcopy(source.get("evidence", [])),
            "verified_by": None,
            "verified_at": None,
            "status": "claimed",
            "notes": "synthetic scenario baseline fixture",
        }
        item.update(updates)
        return item

    def write_baseline(self, entries, scenario="synthetic", **metadata):
        scenario_dir = self.engineering / scenario
        scenario_dir.mkdir(parents=True, exist_ok=True)
        path = scenario_dir / "baseline.json"
        payload = {"scenario": scenario, "entries": entries}
        payload.update(metadata)
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return path

    def write_ledger(self, entries):
        self.ledger_path.write_text(
            json.dumps({"schema_version": "1.0", "entries": entries}, indent=2) + "\n",
            encoding="utf-8",
        )

    def run_validation(self):
        return validate(self.ledger_path, self.engineering, SCHEMA_DIR, self.repo_roots)

    def test_schemas_load_and_meta_validate(self):
        schemas = load_schemas(SCHEMA_DIR)
        self.assertEqual(set(schemas), {"ledger", "defect", "round"})
        for schema in schemas.values():
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_valid_claimed_entry_passes(self):
        self.write_ledger([self.entry()])
        self.assertEqual(self.run_validation(), [])

    def test_l2_without_evidence_is_rejected(self):
        self.write_ledger([self.entry(level="L2", evidence=[])])
        errors = self.run_validation()
        self.assertTrue(any("L2 requires evidence" in error for error in errors), errors)

    def test_l3_without_verified_by_is_rejected(self):
        self.write_ledger([self.entry(level="L3")])
        errors = self.run_validation()
        self.assertTrue(any("L3 requires verified_by" in error for error in errors), errors)

    def test_evidence_sha256_mismatch_is_rejected(self):
        self.write_ledger([self.entry(evidence=[self.evidence(digest="0" * 64)])])
        errors = self.run_validation()
        self.assertTrue(any("sha256 mismatch" in error for error in errors), errors)

    def test_repository_percentage_completion_wording_is_rejected_with_location(self):
        self.write_ledger([self.entry()])
        (self.engineering / "README.md").write_text("仓库完成 80%\n", encoding="utf-8")
        errors = self.run_validation()
        self.assertTrue(any("README.md:1:" in error and "完成 80%" in error for error in errors), errors)

    def test_closed_defect_without_verdict_file_is_rejected(self):
        self.write_ledger([self.entry()])
        missing = self.evidence(path="missing-verdict.json", digest="0" * 64)
        defect = {
            "id": "synthetic-defect",
            "scenario": "synthetic",
            "repo": "SyntheticRepo",
            "capability": "synthetic invariant",
            "condition": "unit square",
            "impact": {
                "metric": "invariant residual",
                "estimate": "1e-3",
                "description": "synthetic impact",
            },
            "evidence": [self.evidence()],
            "status": "closed",
            "closure": {
                "verdict": missing,
                "verified_by": "independent-review",
                "verified_at": "2026-01-01T00:00:00Z",
            },
        }
        (self.engineering / "defects.json").write_text(
            json.dumps({"schema_version": "1.0", "defects": [defect]}) + "\n",
            encoding="utf-8",
        )
        errors = self.run_validation()
        self.assertTrue(any("no corresponding verification verdict file" in error for error in errors), errors)

    def test_closed_defect_with_pass_verdict_passes(self):
        self.write_ledger([self.entry()])
        verdict_path = self.repo / "verdict.json"
        verdict_path.write_text(json.dumps({"verdict": "PASS"}) + "\n", encoding="utf-8")
        verdict = self.evidence(path="verdict.json")
        defect = {
            "id": "synthetic-defect",
            "scenario": "synthetic",
            "repo": "SyntheticRepo",
            "capability": "synthetic invariant",
            "condition": "unit square",
            "impact": {
                "metric": "invariant residual",
                "estimate": "1e-3",
                "description": "synthetic impact",
            },
            "evidence": [self.evidence()],
            "status": "closed",
            "closure": {
                "verdict": verdict,
                "verified_by": "independent-review",
                "verified_at": "2026-01-01T00:00:00Z",
            },
        }
        (self.engineering / "defects.json").write_text(
            json.dumps({"schema_version": "1.0", "defects": [defect]}) + "\n",
            encoding="utf-8",
        )
        self.assertEqual(self.run_validation(), [])

    def test_evidence_path_traversal_is_rejected(self):
        self.write_ledger([self.entry(evidence=[self.evidence(path="../evidence.txt", digest="0" * 64)])])
        errors = self.run_validation()
        self.assertTrue(any("may not contain '..'" in error for error in errors), errors)

    def test_productivity_recomputes_four_metrics_from_fixture(self):
        ledger = {
            "schema_version": "1.0",
            "entries": [
                self.entry(
                    level="L2",
                    status="verified",
                    previous_level="L1",
                    verified_by="independent-review",
                    verified_at="2026-01-02T12:00:00Z",
                )
            ],
        }
        self.write_ledger(ledger["entries"])
        rounds_dir = self.engineering / "synthetic" / "rounds"
        rounds_dir.mkdir(parents=True)
        (rounds_dir / "ROUND_01.json").write_text(
            json.dumps(
                {
                    "round": 1,
                    "scenario": "synthetic",
                    "status": "closed",
                    "verdict": "PASS",
                    "closed_at": "2026-01-02T10:00:00Z",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        defect = {
            "id": "synthetic-defect",
            "status": "closed",
            "closure": {"verified_at": "2026-01-02T11:00:00Z"},
        }
        (self.engineering / "synthetic" / "defects.json").write_text(
            json.dumps({"schema_version": "1.0", "defects": [defect]}) + "\n",
            encoding="utf-8",
        )
        result = compute_metrics(self.ledger_path, self.engineering)
        self.assertEqual(
            result["metrics"],
            {"rounds_closed": 1, "defects_closed": 1, "independent_pass": 1, "level_ups": 1},
        )
        self.assertEqual(
            result["by_day"]["2026-01-02"],
            {"rounds_closed": 1, "defects_closed": 1, "independent_pass": 1, "level_ups": 1},
        )

    def test_productivity_missing_inputs_returns_zero_with_explanation(self):
        result = compute_metrics(self.root / "missing.json", self.root / "missing-engineering")
        self.assertEqual(
            result["metrics"],
            {"rounds_closed": 0, "defects_closed": 0, "independent_pass": 0, "level_ups": 0},
        )
        self.assertTrue(any("all metrics are zero" in note for note in result["notes"]))

    def test_maturity_rubric_matches_canonical_six_levels(self):
        text = (ROOT / "engineering" / "MATURITY.md").read_text(encoding="utf-8")
        expected = {
            "L0": "The code can run.",
            "L1": "analytical, conservation, or convergence-order checks",
            "L2": "quantitatively validated against a qualified standard benchmark",
            "L3": "independent adjudication of `PASS`",
            "L4": "modeling → computation → post-processing → report",
            "L5": "scalable, stable, traceable, and validated in real engineering use",
        }
        for level, phrase in expected.items():
            section = text.split(f"### {level} —", 1)[1].split("### ", 1)[0]
            self.assertIn(phrase, section)
            self.assertIn("**Required evidence.**", section)

    def test_repository_scenario_cards_use_canonical_rubric_and_registration(self):
        errors = validate_scenario_baselines(
            ROOT / "engineering" / "maturity_ledger.json",
            ROOT / "engineering",
        )
        self.assertEqual(errors, [])

    def test_valid_scenario_baseline_registration_passes(self):
        source = self.baseline_entry()
        self.write_ledger([self.registered_baseline_entry(source)])
        self.write_baseline([source])
        (self.engineering / "synthetic" / "baseline.md").write_text(
            "Levels are defined in MATURITY.md.\n", encoding="utf-8"
        )
        self.assertEqual(self.run_validation(), [])

    def test_missing_scenario_baseline_registration_is_rejected(self):
        self.write_ledger([])
        self.write_baseline([self.baseline_entry()])
        errors = self.run_validation()
        self.assertTrue(any("missing ledger entry" in error for error in errors), errors)

    def test_duplicate_scenario_baseline_registration_is_rejected(self):
        source = self.baseline_entry()
        registered = self.registered_baseline_entry(source)
        self.write_ledger([registered, copy.deepcopy(registered)])
        self.write_baseline([source])
        errors = self.run_validation()
        self.assertTrue(any("expected exactly one ledger entry" in error for error in errors), errors)

    def test_scenario_baseline_evidence_mismatch_is_rejected(self):
        source = self.baseline_entry()
        registered = self.registered_baseline_entry(source)
        registered["evidence"][0]["note"] = "altered evidence metadata"
        self.write_ledger([registered])
        self.write_baseline([source])
        errors = self.run_validation()
        self.assertTrue(any("mismatched evidence" in error for error in errors), errors)

    def test_card_local_level_redefinition_is_rejected(self):
        source = self.baseline_entry()
        self.write_ledger([self.registered_baseline_entry(source)])
        self.write_baseline([source])
        (self.engineering / "synthetic" / "baseline.md").write_text(
            "- L3 — automated regression and cross-condition consistency.\n", encoding="utf-8"
        )
        errors = self.run_validation()
        self.assertTrue(
            any("card-local maturity level redefinition" in error and "baseline.md:1:" in error for error in errors),
            errors,
        )

    def test_card_local_json_level_redefinition_is_rejected(self):
        source = self.baseline_entry()
        self.write_ledger([self.registered_baseline_entry(source)])
        self.write_baseline([source], level_scale={"L3": "card-local definition"})
        errors = self.run_validation()
        self.assertTrue(
            any("card-local maturity level redefinition" in error and "baseline.json:" in error for error in errors),
            errors,
        )

    def test_null_level_gap_registration_passes(self):
        source = self.baseline_entry(
            level=None,
            status="gap",
            evidence=[{"type": "cross_repository_audit", "observation": "synthetic gap"}],
        )
        self.write_ledger([self.registered_baseline_entry(source)])
        self.write_baseline([source])
        self.assertEqual(self.run_validation(), [])

    def test_unverified_l4_is_rejected(self):
        self.write_ledger([self.entry(level="L4")])
        errors = self.run_validation()
        self.assertTrue(any("may not exceed L2" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
