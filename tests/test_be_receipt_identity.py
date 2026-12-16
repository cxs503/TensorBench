"""Exercise the real publication checker against committed bytes in a local Git repo.

Fixtures are intentionally synthetic verifier inputs, not scientific evidence.
"""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parents[1] / "docs/m22925/check_verdict_row.py"


@pytest.fixture
def witness(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("receipt_identity_checker", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args],
                                       text=True, stderr=subprocess.STDOUT).strip()

    git("init", "-q")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "Receipt test")
    reviewed = "a" * 40
    receipt = {
        "verdict": "pass", "checks_not_run": [], "blocking_conditions": [],
        "independence": "independent", "reviewed_commit": reviewed,
        "rerun": {"exit_code": 0},
        "six_checks": [{"check_id": c, "state": "passed"} for c in module.SIX_CHECKS],
    }

    def publish(value=receipt, repo="TensorBench", digest_override=None):
        raw = json.dumps(value).encode()
        (tmp_path / "receipt.json").write_bytes(raw)
        git("add", "receipt.json")
        git("commit", "-qm", "receipt fixture", "--allow-empty")
        commit = git("rev-parse", "HEAD")
        git("update-ref", "refs/remotes/origin/main", commit)
        digest = digest_override or hashlib.sha256(raw).hexdigest()
        ref = f"{repo}@{commit}:receipt.json#sha256:{digest}"
        return {"acceptance_evidence": {
            "reviewed_commit": reviewed, "review_receipt_ref": ref,
            "validation_report_ref": ref,
        }}

    return module, receipt, publish


def test_valid_receipt_and_refs(witness):
    checker, receipt, publish = witness
    product = publish()
    assert all(c["state"] == "passed" for c in checker.check_refs(product))
    assert checker.check_receipt(product)["state"] == "passed"


def test_foreign_repository_label_rejected(witness):
    checker, receipt, publish = witness
    product = publish(repo="OtherRepo")
    assert all(c["state"] == "failed" for c in checker.check_refs(product))
    assert checker.check_receipt(product)["state"] == "failed"


def test_receipt_hash_recomputed_by_receipt_checker(witness):
    checker, receipt, publish = witness
    assert checker.check_receipt(publish(digest_override="0" * 64))["state"] == "failed"


@pytest.mark.parametrize("mutation", ["duplicate", "unknown", "missing", "bad_item", "boolean_exit"])
def test_ambiguous_or_invalid_six_check_receipt_rejected(witness, mutation):
    checker, receipt, publish = witness
    if mutation == "duplicate":
        receipt["six_checks"].insert(0, {"check_id": checker.SIX_CHECKS[0], "state": "failed"})
    elif mutation == "unknown":
        receipt["six_checks"].append({"check_id": "unexpected", "state": "passed"})
    elif mutation == "missing":
        receipt["six_checks"].pop()
    elif mutation == "bad_item":
        receipt["six_checks"].append(None)
    elif mutation == "boolean_exit":
        receipt["rerun"]["exit_code"] = False
    assert checker.check_receipt(publish(receipt))["state"] == "failed"
