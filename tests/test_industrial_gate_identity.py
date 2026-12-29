"""Adversarial metadata mutations, not new scientific acceptance evidence."""
import pytest

from tensorbench.industrial_gate import screen
from test_industrial_gate import IndustrialGateTest


def inputs():
    existing = IndustrialGateTest()
    existing.setUp()
    policy = existing.policy
    # Isolate metadata screening at L1; the archived BEM failure remains L3 FAIL.
    policy["criteria"]["implementation"] = {"protocol": "metadata-test-only"}
    item = {**existing.review, "criterion": "implementation",
            "protocol": "metadata-test-only", "verdict": "pass"}
    return policy, item


@pytest.mark.parametrize("mutation,reason", [
    ({"reviewer": " "}, "independence_missing"),
    ({"producer": "\t"}, "independence_missing"),
    ({"reviewer": 7}, "independence_missing"),
    ({"producer": ["archive"]}, "independence_missing"),
    ({"reviewer": " TensorBEM archive "}, "independence_missing"),
    ({"reviewer": "tensorbem ARCHIVE"}, "independence_missing"),
    ({"evidence_uri": "\n\t"}, "untraceable"),
    ({"evidence_uri": {"path": "evidence.json"}}, "untraceable"),
    ({"evidence_sha256": None}, "untraceable"),
    ({"evidence_sha256": 123}, "untraceable"),
])
def test_bad_metadata_cannot_promote(mutation, reason):
    policy, item = inputs()
    result = screen(policy, [{**item, **mutation}], "success")
    assert result["screened_level"] == 0
    assert result["blockers"]["implementation"] == reason
    assert not result["engineering_release"]


def test_distinct_nonempty_identity_and_traceable_metadata_control():
    policy, item = inputs()
    result = screen(policy, [item], "success")
    assert result["screened_level"] == 1
    assert not result["engineering_release"]
