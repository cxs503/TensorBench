"""Engineering acceptance card tests — icebreaker continuous navigation (ice).

Validates the pre-registered engineering card in `engineering/ice/`:
- acceptance targets are quantified with comparator/condition/reference;
- references carry a qualification and no empirical formula is used as a
  gate reference (red line: empirical formulas are L2-only, never experiment);
- defects map to real acceptance targets;
- Round 1 carries >= 2 falsifiable hypotheses and a verification model family
  distinct from the development family;
- cross-file JSON self-consistency;
- site-gate cleanliness (no container paths / mission ids / seat / model names).

These are card-integrity tests, not solver tests: they run on the JSON/MD
deliverables only and do not require the solver repos to be mounted. The
evidence sha256 check is enabled only when the ecosystem root is provided via
the TENSOR_ECOSYSTEM_ROOT environment variable (the card itself never embeds
a container path).
"""
import hashlib
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICE = ROOT / "engineering" / "ice"

# Solver-repo root for the evidence sha256 check — supplied by the environment,
# never hard-coded in the card or the test (site-gate rule).
ECOSYSTEM_ROOT = os.environ.get("TENSOR_ECOSYSTEM_ROOT")
REPO_ROOTS = (
    {r: Path(ECOSYSTEM_ROOT) / r for r in ("TensorDEM", "TensorIce", "TensorFEM", "TensorLBM")}
    if ECOSYSTEM_ROOT
    else {}
)

ALLOWED_QUALIFICATIONS = {"experiment", "empirical-formula", "literature-unquantified"}
ALLOWED_STATUS = {"open", "diagnosed", "fixed-pending-verification", "closed"}
ALLOWED_LEVELS = {"L0", "L1", "L2", "L3", "L4", "L5"}
REQUIRED_TARGET_FIELDS = {
    "id", "group", "name", "statement", "metric", "comparator",
    "condition", "reference", "reference_qualification", "rationale", "status",
}
REQUIRED_REFERENCE_FIELDS = {
    "id", "quantity", "value", "unit", "source", "qualification",
    "convention", "allowed_use", "uncertainty",
}
REQUIRED_DEFECT_FIELDS = {"id", "title", "impact", "evidence", "status"}

# Generic leak patterns: container paths, mission ids, seat names, model names.
# These are deliberately non-site-specific (the authoritative site_gate scan is
# run by the engineering chief before commit; this test is a self-contained guard).
LEAK_PATTERNS = (
    r"/root/", r"/home/", r"tp-agent", r"tensor-ecosystem",
    r"m\d{4,}", r"cxs\d+", r"p\d{3,}w\d", r"cj\d+", r"fetch_", r"stage_dir",
)


def load(name):
    return json.loads((ICE / name).read_text(encoding="utf-8"))


def ref_id(reference):
    """Leading token of a reference string ('REF-UIK-LEVEL (note)' -> 'REF-UIK-LEVEL';
    'none (...)' -> 'none')."""
    return reference.split(" ")[0].split("(")[0].strip()


def is_gated(target):
    """A target is gated when its comparator is not a 'report' statement."""
    return not target["comparator"].strip().lower().startswith("report")


class IceEngineeringCardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.acceptance = load("acceptance.json")
        cls.references = load("references.json")
        cls.baseline = load("baseline.json")
        cls.defects = load("defects.json")
        cls.round1 = load("rounds/ROUND_01.json")
        cls.target_ids = {t["id"] for t in cls.acceptance["targets"]}
        cls.ref_ids = {r["id"] for r in cls.references["references"]}

    # --- 1. acceptance targets are quantified --------------------------------
    def test_acceptance_targets_fully_quantified(self):
        """Every target carries the full pre-registration field set."""
        for t in self.acceptance["targets"]:
            missing = REQUIRED_TARGET_FIELDS - set(t)
            self.assertEqual(
                missing, set(),
                f"target {t['id']} missing fields: {sorted(missing)}",
            )
            # a gated target must have a real comparator (not a report statement)
            if is_gated(t):
                self.assertNotIn(
                    "no gate", t["comparator"].lower(),
                    f"target {t['id']} comparator contradicts its gated status",
                )

    def test_acceptance_gates_have_experiment_or_benchmark_reference(self):
        """Gated targets that compare against a reference value must use an
        experiment (or pre-registered analytical benchmark) reference — never
        an empirical formula (red line: empirical formulas are L2-only)."""
        for t in self.acceptance["targets"]:
            if not is_gated(t):
                continue  # report-only / pending-reference targets are not gated
            if ref_id(t["reference"]) == "none":
                continue  # self-consistency gate (conservation/Courant): no reference value
            q = t["reference_qualification"]
            self.assertIn(
                q, {"experiment"},
                f"target {t['id']} gate uses reference_qualification={q!r}; "
                "only experiment (or a pre-registered analytical benchmark) "
                "may gate an acceptance target",
            )

    # --- 2. references carry qualification ------------------------------------
    def test_references_qualified_and_traceable(self):
        """Every reference has the full field set and a valid qualification."""
        for r in self.references["references"]:
            missing = REQUIRED_REFERENCE_FIELDS - set(r)
            self.assertEqual(
                missing, set(),
                f"reference {r['id']} missing fields: {sorted(missing)}",
            )
            self.assertIn(
                r["qualification"], ALLOWED_QUALIFICATIONS,
                f"reference {r['id']} has invalid qualification {r['qualification']!r}",
            )
            src = r["source"]
            self.assertIn("repo", src, f"reference {r['id']} source lacks repo")
            self.assertIn("path", src, f"reference {r['id']} source lacks path")
            self.assertIn("sha256", src, f"reference {r['id']} source lacks sha256")
            self.assertTrue(
                re.fullmatch(r"[0-9a-f]{64}", src["sha256"]),
                f"reference {r['id']} sha256 is not a 64-hex digest",
            )

    def test_no_empirical_formula_used_as_gate_reference(self):
        """No acceptance gate may point at an empirical-formula or
        literature-unquantified reference as its ground-truth value."""
        for t in self.acceptance["targets"]:
            if not is_gated(t):
                continue
            rid = ref_id(t["reference"])
            if rid == "none":
                continue  # self-consistency gate
            ref = next(r for r in self.references["references"] if r["id"] == rid)
            self.assertNotEqual(
                ref["qualification"], "empirical-formula",
                f"gate {rid} is an empirical-formula reference — forbidden as a gate",
            )
            self.assertNotEqual(
                ref["qualification"], "literature-unquantified",
                f"gate {rid} is a literature-unquantified reference — forbidden as a gate",
            )

    # --- 3. defects map to acceptance targets ---------------------------------
    def test_defects_map_to_real_targets(self):
        """Every defect's impact.target must exist in acceptance.json."""
        for d in self.defects["defects"]:
            missing = REQUIRED_DEFECT_FIELDS - set(d)
            self.assertEqual(
                missing, set(),
                f"defect {d['id']} missing fields: {sorted(missing)}",
            )
            self.assertIn(
                d["status"], ALLOWED_STATUS,
                f"defect {d['id']} has invalid status {d['status']!r}",
            )
            tgt = d["impact"]["target"]
            self.assertIn(
                tgt, self.target_ids,
                f"defect {d['id']} impact.target={tgt!r} is not an acceptance target",
            )
            ev = d["evidence"]
            self.assertIn("path", ev, f"defect {d['id']} evidence lacks path")
            self.assertTrue(
                re.fullmatch(r"[0-9a-f]{64}", ev["sha256"]),
                f"defect {d['id']} evidence sha256 is not a 64-hex digest",
            )

    def test_defects_ranked_by_resistance_impact(self):
        """Defects are ordered by impact on the resistance target (R1/R2)."""
        # D1 (thin-ice, high) must precede D6 (convergence, medium) in the list
        order = [d["id"] for d in self.defects["defects"]]
        self.assertLess(order.index("D1"), order.index("D6"),
                        "defects must be ranked by impact on the resistance target")

    # --- 4. Round 1: hypotheses + verification family -------------------------
    def test_round1_has_falsifiable_hypotheses(self):
        """Round 1 carries >= 2 falsifiable hypotheses with predictions."""
        hyps = self.round1["hypotheses"]
        self.assertGreaterEqual(len(hyps), 2, "need >= 2 falsifiable hypotheses")
        for h in hyps:
            for field in ("id", "statement", "falsifiable_prediction",
                          "if_falsified", "discriminating_experiment", "targets"):
                self.assertIn(field, h, f"hypothesis {h['id']} lacks {field}")
            # a falsifiable prediction must be a quantified claim
            self.assertRegex(
                h["falsifiable_prediction"], r"[<>=]|within|improves|passes",
                f"hypothesis {h['id']} prediction is not falsifiable/quantitative",
            )

    def test_round1_verification_family_differs_from_development(self):
        """Verification model family must differ from the development family."""
        dev = self.round1["verification"]["development_model_family"]
        ver = self.round1["verification"]["verification_model_family"]
        self.assertNotEqual(dev, ver, "verification family must differ from development")
        self.assertNotIn(
            "discrete-element", ver.lower(),
            "verification family must not reuse the developer's DEM model",
        )
        self.assertIn(
            "blind", self.round1["verification"]["blind_review_rule"].lower(),
            "blind-review rule must be stated",
        )

    def test_round1_has_stop_rules_and_compute_cap(self):
        """Round 1 pre-registers stop rules and a compute budget cap."""
        self.assertGreaterEqual(len(self.round1["stop_rules"]), 3)
        cap = self.round1["compute_plan"]["hard_cap_core_hours"]
        self.assertIsInstance(cap, (int, float))
        self.assertGreater(cap, 0)

    # --- 5. cross-file self-consistency ---------------------------------------
    def test_cross_file_reference_and_target_consistency(self):
        """Every reference id used by acceptance/defects/rounds exists in
        references.json; every target id used by defects/rounds exists in
        acceptance.json."""
        for t in self.acceptance["targets"]:
            rid = ref_id(t["reference"])
            if rid != "none":
                self.assertIn(
                    rid, self.ref_ids,
                    f"target {t['id']} references unknown id {rid!r}",
                )
        for d in self.defects["defects"]:
            self.assertIn(d["impact"]["target"], self.target_ids)
        for h in self.round1["hypotheses"]:
            for tgt in h["targets"]:
                self.assertIn(tgt, self.target_ids,
                              f"hypothesis {h['id']} targets unknown id {tgt!r}")
        for e in self.round1["experiments"]:
            for tgt in e["targets"]:
                self.assertIn(tgt, self.target_ids,
                              f"experiment {e['id']} targets unknown id {tgt!r}")

    def test_baseline_levels_and_verified_status(self):
        """Baseline entries use L0-L5 and no entry is 'verified' without a
        verification single (verified_by)."""
        for e in self.baseline["entries"]:
            self.assertIn(e["level"], ALLOWED_LEVELS,
                          f"baseline {e['solver']}/{e['capability']} has bad level {e['level']!r}")
            self.assertIn(e["status"], {"claimed", "verified"})
            if e["status"] == "verified":
                self.assertIsNotNone(e["verified_by"],
                                     "verified entry must name a verification single")
                self.assertIsNotNone(e["verified_at"])
            else:
                self.assertIsNone(e["verified_by"],
                                  "claimed entry must not carry a verification single")

    # --- 6. site-gate cleanliness (self-contained guard) ----------------------
    def test_site_gate_clean(self):
        """No container path / mission id / seat / model-name / site info in the
        card deliverables. (The authoritative site_gate scan is run by the
        engineering chief before commit; this test is a self-contained guard.)"""
        for f in sorted(ICE.rglob("*")):
            if not f.is_file():
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            for pat in LEAK_PATTERNS:
                self.assertFalse(
                    re.search(pat, txt),
                    f"{f} leaks pattern {pat!r}",
                )

    # --- 7. evidence sha256 matches the referenced file (zero hand-copy) ------
    def test_evidence_sha256_matches_referenced_file(self):
        """Where the ecosystem root is provided, the declared sha256 must match
        the actual file (zero hand-copy). Skipped when the root is not set."""
        if not REPO_ROOTS:
            self.skipTest("TENSOR_ECOSYSTEM_ROOT not set — evidence check skipped")
        checked = 0
        for r in self.references["references"]:
            repo = r["source"]["repo"]
            root = REPO_ROOTS.get(repo)
            if root is None or not root.is_dir():
                continue
            p = root / r["source"]["path"]
            if not p.is_file():
                self.fail(f"reference {r['id']} file missing: {p}")
            actual = hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(
                actual, r["source"]["sha256"],
                f"reference {r['id']} sha256 mismatch: declared "
                f"{r['source']['sha256']} vs actual {actual}",
            )
            checked += 1
        self.assertGreaterEqual(checked, 1, "no evidence file was checked")


if __name__ == "__main__":
    unittest.main()
