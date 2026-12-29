import json
import unittest
from pathlib import Path
from tensorbench.industrial_shared import inspect

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "benchmarks/cases/tp_gemm_d3q19_step_ad"
SNAPSHOT = ROOT / "industrial/tis01/shared_revision_snapshot.json"


class SharedEvidenceTest(unittest.TestCase):
    def test_real_archive_and_drift(self):
        report = inspect(CASE, json.loads(SNAPSHOT.read_text()))
        self.assertEqual(report["archive_recheck"], "passed")
        self.assertEqual(report["criteria_count"], 9)
        self.assertFalse(report["current_revision_evidence"])
        self.assertEqual(sum(not p["matches"] for p in report["pin_drift"].values()),4)
        self.assertFalse(report["migration_authorized"])

    def test_missing_snapshot_blocks(self):
        report = inspect(CASE, {})
        self.assertFalse(report["current_revision_evidence"])

    def test_exact_archive_pins_not_release(self):
        pins = json.loads((CASE/"pinned.json").read_text())["repositories"]
        report = inspect(CASE, {k:v["commit"] for k,v in pins.items()})
        self.assertTrue(report["current_revision_evidence"])
        self.assertFalse(report["migration_authorized"])
