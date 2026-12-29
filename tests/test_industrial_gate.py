"""Regression tests use actual rechecked Wigley scores; mutations are negative tests."""
import copy
import hashlib
import json
import unittest
from pathlib import Path

from tensorbench.industrial_gate import LEVELS, screen

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "industrial/tis01/bem_recheck.json"


class IndustrialGateTest(unittest.TestCase):
    def setUp(self):
        data = json.loads(EVIDENCE.read_text())
        finest = next(r for r in data["results"] if r["hull"] == "III" and r["panels"] == 760)
        self.policy = {
            "project": "TensorBEM", "scope": "Wigley-III-zero-speed-drift",
            "revision": data["revision"],
            "criteria": {k: {"protocol": "unapproved:" + k} for keys in LEVELS.values() for k in keys},
        }
        self.policy["criteria"]["external_validation"] = {
            "protocol": "Wigley-table10-project-gate",
            "metrics": {"nrms": {"op": "<=", "threshold": data["limits"]["nrms"]},
                        "nmax": {"op": "<=", "threshold": data["limits"]["nmax"]}},
        }
        self.review = {
            **{k: self.policy[k] for k in ("project", "scope", "revision")},
            "criterion": "external_validation", "protocol": "Wigley-table10-project-gate",
            "verdict": finest["verdict"], "reference_kind": "experiment",
            "producer": "TensorBEM archive", "reviewer": "TIS score recheck",
            "evidence_uri": "industrial/tis01/bem_recheck.json",
            "evidence_sha256": hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(),
            "metrics": {k: finest[k] for k in ("nrms", "nmax")},
        }

    def test_archived_failure_retained(self):
        verdict = screen(self.policy, [self.review], "unknown")
        self.assertEqual(verdict["blockers"]["external_validation"], "fail")
        self.assertEqual(verdict["screened_level"], 0)
        self.assertFalse(verdict["engineering_release"])

    def test_false_pass_cannot_override_actual_metrics(self):
        item = {**self.review, "verdict": "pass"}
        self.assertEqual(screen(self.policy,[item],"success")["blockers"]["external_validation"],
                         "metric_missing_or_out_of_bounds")

    def test_stale_evidence(self):
        item = {**self.review, "revision": "0"*40}
        self.assertEqual(screen(self.policy,[item],"success")["blockers"]["external_validation"],
                         "stale_or_wrong_scope")

    def test_missing_and_duplicate(self):
        self.assertEqual(screen(self.policy, [], "success")["blockers"]["external_validation"], "missing")
        with self.assertRaises(ValueError):
            screen(self.policy,[self.review,self.review],"success")

    def test_nonfinite(self):
        item = copy.deepcopy(self.review)
        item["verdict"] = "pass"
        item["metrics"]["nrms"] = float("nan")
        self.assertEqual(screen(self.policy,[item],"success")["blockers"]["external_validation"],
                         "metric_missing_or_out_of_bounds")

    def test_correlation_not_experiment(self):
        item = {**self.review, "verdict": "pass", "reference_kind": "correlation"}
        self.assertEqual(screen(self.policy,[item],"success")["blockers"]["external_validation"],
                         "not_experimental_validation")
