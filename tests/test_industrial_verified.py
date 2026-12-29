"""Real archived records; adversarial mutations are gate tests, not measurements."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from tensorbench.industrial_gate import LEVELS
from tensorbench.industrial_verified import verify_and_screen

ROOT=Path(__file__).resolve().parents[1]

class VerifiedTest(unittest.TestCase):
    def setUp(self):
        self.uri="industrial/tis01/shared_recheck.json"
        raw=(ROOT/self.uri).read_bytes()
        d=json.loads(raw)
        self.rev=d["pin_drift"]["TensorPhysics"]["pin"]
        metric="forward_rel_diff_fp64::tensorlbm"
        self.p={"project":"TensorPhysics","scope":d["case"],"revision":self.rev,"required_ci_workflows":["tests"],
                "criteria":{k:{"protocol":"not-reviewed-"+k} for keys in LEVELS.values() for k in keys}}
        self.p["criteria"]["implementation"]={"protocol":"AG-01-archive-only","metrics":{metric:{"op":"<=","threshold":1e-12}},
            "evidence":{"revision_pointer":"/pin_drift/TensorPhysics/pin","match":{"/case":d["case"],"/new_timing_measurements":False},
                        "verdict_pointer":"/archive_recheck","metric_pointers":{metric:"/metrics/"+metric}}}
        self.r={"criterion":"implementation","project":self.p["project"],"scope":self.p["scope"],"revision":self.rev,
                "protocol":"AG-01-archive-only","verdict":"pass","reviewer":"TIS archive recheck","producer":"AG-01 original run",
                "evidence_uri":self.uri,"evidence_sha256":hashlib.sha256(raw).hexdigest(),"metrics":{metric:d["metrics"][metric]}}
    def go(self,p=None,r=None,ci=None):
        return verify_and_screen(p or self.p,[r or self.r],ci,ROOT)
    def test_actual_archive(self):
        result=self.go()
        self.assertEqual(result["screened_level"],1)
        self.assertFalse(result["engineering_release"])
        self.assertEqual(result["artifact_errors"],{})
    def test_forged_metric(self):
        r=copy.deepcopy(self.r)
        r["metrics"]["forward_rel_diff_fp64::tensorlbm"]=-1.0
        self.assertEqual(self.go(r=r)["screened_level"],0)
    def test_hash_mismatch(self):
        self.assertEqual(self.go(r={**self.r,"evidence_sha256":"0"*64})["screened_level"],0)
    def test_path_escape(self):
        self.assertEqual(self.go(r={**self.r,"evidence_uri":"../shared_recheck.json"})["screened_level"],0)
    def test_scope_mismatch(self):
        p=copy.deepcopy(self.p)
        p["criteria"]["implementation"]["evidence"]["match"]["/case"]="other"
        self.assertEqual(self.go(p=p)["screened_level"],0)
    def test_missing_binding(self):
        p=copy.deepcopy(self.p)
        del p["criteria"]["implementation"]["evidence"]
        self.assertEqual(self.go(p=p)["screened_level"],0)
    def test_stale_ci(self):
        self.assertEqual(self.go(ci={"project":self.p["project"],"revision":"0"*40,"runs":[]})["ci"],"unknown")
    def test_actual_bem_failure_cannot_be_promoted(self):
        uri="industrial/tis01/bem_recheck.json"
        raw=(ROOT/uri).read_bytes(); d=json.loads(raw); row=d["results"][2]
        p=copy.deepcopy(self.p); p.update(project="TensorBEM",scope="Wigley-III-760",revision=d["revision"])
        p["criteria"]["implementation"]={"protocol":"Wigley-table10","metrics":{"nrms":{"op":"<=","threshold":.2}},
             "evidence":{"revision_pointer":"/revision","match":{"/results/2/hull":"III","/results/2/panels":760},
                         "verdict_pointer":"/results/2/verdict","metric_pointers":{"nrms":"/results/2/nrms"}}}
        r={**self.r,**{k:p[k] for k in ("project","scope","revision")},"protocol":"Wigley-table10","evidence_uri":uri,
           "evidence_sha256":hashlib.sha256(raw).hexdigest(),"metrics":{"nrms":row["nrms"]}}
        result=self.go(p=p,r=r)
        self.assertEqual(result["screened_level"],0)
        self.assertIn("artifact verdict not passing",result["artifact_errors"]["implementation"])
