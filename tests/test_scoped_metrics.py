"""Scope-qualified metric extension tests (TP-GEMM-D3Q19-STEP-AD spec ticket).

One benchmark case may declare a metric with several measured variants of one
case dimension (for example one solver each): the spec declares ``scopes`` on
the metric, the workload emits flat ``name::scope`` keys in its metrics file,
and the result record carries ``name`` plus ``scope``. Backward compatible:
metrics without ``scopes`` keep the bare name everywhere, and a spec whose
``benchmark.status`` is ``pending`` (workload not implemented yet) validates
but cannot be executed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

from tensorbench import cli
from tensorbench.criteria import (
    QUALIFIER_SEPARATOR,
    compute_score,
    evaluate_criteria,
    metric_contracts,
    metric_key,
    split_metric_key,
)
from tensorbench.runner import run_benchmark, validate_spec

ROOT = Path(__file__).resolve().parents[1]


def make_scoped_spec(command, *, status="experimental", repetitions=3):
    spec = {
        "benchmark": {
            "benchmark_id": "test.scoped",
            "version": "1.0.0",
            "status": status,
        },
        "workload": {
            "workload_id": "scoped",
            "version": "1.0.0",
            "output": {"metrics_file": "metrics.json"},
            "primary_metric": "ratio",
        },
        "execution": {"timeout_seconds": 30},
        "protocol": {"repetitions": repetitions, "warmup": 0},
        "metrics": [
            {
                "name": "ratio",
                "unit": "dimensionless",
                "kind": "measured",
                "aggregation": "median",
                "better": "lower",
                "scopes": ["a", "b"],
            },
            {
                "name": "plain",
                "unit": "dimensionless",
                "kind": "measured",
                "aggregation": "median",
                "better": "lower",
            },
        ],
        "acceptance": {
            "criteria": [
                {
                    "criterion_id": "ratio_a",
                    "metric": "ratio",
                    "scope": "a",
                    "comparator": "<=",
                    "threshold": 1.05,
                },
                {
                    "criterion_id": "ratio_b",
                    "metric": "ratio",
                    "scope": "b",
                    "comparator": "<=",
                    "threshold": 1.05,
                },
            ]
        },
    }
    if command is not None:
        spec["workload"]["command"] = command
    return spec


def test_metric_key_roundtrip():
    assert metric_key("ratio") == "ratio"
    assert metric_key("ratio", "a") == "ratio::a"
    assert split_metric_key("ratio") == ("ratio", None)
    assert split_metric_key("ratio::a") == ("ratio", "a")
    assert QUALIFIER_SEPARATOR == "::"


def test_metric_contracts_expands_scopes():
    spec = make_scoped_spec(["true"])
    contracts = metric_contracts(spec)
    assert set(contracts) == {"ratio", "ratio::a", "ratio::b", "plain"}
    assert contracts["ratio::a"]["scope"] == "a"
    assert contracts["ratio::a"]["better"] == "lower"
    assert "scope" not in contracts["plain"]
    assert "scopes" not in contracts["ratio::a"]


def test_metric_contracts_rejects_bad_scopes():
    for bad in ([], ["a", "a"], ["a", 1], [""]):
        spec = make_scoped_spec(["true"])
        spec["metrics"][0]["scopes"] = list(bad)
        with pytest.raises(ValueError):
            metric_contracts(spec)


def test_evaluate_criteria_scoped_states():
    spec = make_scoped_spec(["true"])
    metrics = {"ratio::a": 1.01, "ratio::b": 1.2}
    acceptance = evaluate_criteria(spec, metrics)
    by_id = {r["criterion_id"]: r for r in acceptance["criteria"]}
    assert by_id["ratio_a"]["state"] == "passed"
    assert by_id["ratio_a"]["scope"] == "a"
    assert by_id["ratio_b"]["state"] == "failed"
    assert by_id["ratio_b"]["value"] == 1.2
    assert acceptance["status"] == "failed"
    assert acceptance["criteria_passed"] == 1

    missing = evaluate_criteria(spec, {"ratio::a": 1.01})
    by_id = {r["criterion_id"]: r for r in missing["criteria"]}
    assert by_id["ratio_b"]["state"] == "not_measured"
    assert missing["status"] == "not_evaluated"


def test_validate_spec_pending_allows_missing_command():
    validate_spec(make_scoped_spec(None, status="pending"))


def test_validate_spec_non_pending_requires_command():
    with pytest.raises(ValueError, match="command"):
        validate_spec(make_scoped_spec(None, status="experimental"))
    with pytest.raises(ValueError, match="command"):
        validate_spec(make_scoped_spec(None, status=""))


def test_validate_spec_rejects_unknown_status():
    with pytest.raises(ValueError, match="status"):
        validate_spec(make_scoped_spec(["true"], status="bogus"))


def test_validate_spec_scoped_metric_requires_scope_on_criterion():
    spec = make_scoped_spec(["true"])
    del spec["acceptance"]["criteria"][0]["scope"]
    with pytest.raises(ValueError, match="must name one"):
        validate_spec(spec)


def test_validate_spec_rejects_undeclared_scope():
    spec = make_scoped_spec(["true"])
    spec["acceptance"]["criteria"][0]["scope"] = "c"
    with pytest.raises(ValueError, match="not declared"):
        validate_spec(spec)


def test_run_benchmark_scoped_metrics_end_to_end(tmp_path):
    workload = (
        "import json; json.dump("
        "{'ratio::a': 1.01, 'ratio::b': 1.2, 'plain': 0.5}, "
        "open('metrics.json', 'w'))"
    )
    spec = make_scoped_spec([sys.executable, "-c", workload])
    spec["workload"]["cwd"] = str(tmp_path)
    result = run_benchmark(spec, tmp_path)

    by_name = {}
    for entry in result["metrics"]:
        by_name.setdefault(entry["name"], []).append(entry)
    assert [e["scope"] for e in by_name["ratio"]] == ["a", "b"]
    assert by_name["ratio"][0]["value"] == 1.01
    assert by_name["ratio"][1]["value"] == 1.2
    assert "scope" not in by_name["plain"][0]

    by_id = {r["criterion_id"]: r for r in result["acceptance"]["criteria"]}
    assert by_id["ratio_a"]["state"] == "passed"
    assert by_id["ratio_b"]["state"] == "failed"
    assert result["validation"]["correctness"] == "failed"

    # The scoped primary metric reports the worst scope in the better direction.
    primary = result["score"]["primary_metric"]
    assert primary["name"] == "ratio"
    assert primary["scope"] == "b"
    assert primary["value"] == 1.2

    schema = json.loads(
        (ROOT / "schemas" / "benchmark-result.schema.json").read_text(encoding="utf-8")
    )
    jsonschema.validate(result, schema)


def test_run_benchmark_rejects_pending_spec(tmp_path):
    with pytest.raises(ValueError, match="pending"):
        run_benchmark(make_scoped_spec(None, status="pending"), tmp_path)


def test_cli_validate_spec_pending(tmp_path, monkeypatch, capsys):
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(
        json.dumps(make_scoped_spec(None, status="pending")), encoding="utf-8"
    )
    monkeypatch.setattr(
        sys, "argv", ["tensorbench", "validate-spec", "--spec", str(spec_path)]
    )
    assert cli.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is True
    assert payload["status"] == "pending"
    assert payload["metrics_declared"] == 2
    assert payload["criteria_declared"] == 2


def test_cli_validate_spec_rejects_bad_spec(tmp_path, monkeypatch, capsys):
    spec_path = tmp_path / "spec.json"
    spec = make_scoped_spec(["true"])
    spec["acceptance"]["criteria"][0]["scope"] = "c"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv", ["tensorbench", "validate-spec", "--spec", str(spec_path)]
    )
    assert cli.main() == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is False
    assert payload["errors"]


def test_compute_score_scoped_primary_picks_worst_scope():
    spec = make_scoped_spec(["true"])
    acceptance = evaluate_criteria(spec, {"ratio::a": 1.01, "ratio::b": 1.2})
    score = compute_score(spec, acceptance, {"ratio::a": 1.01, "ratio::b": 1.2})
    assert score["primary_metric"]["scope"] == "b"
    assert score["primary_metric"]["value"] == 1.2
