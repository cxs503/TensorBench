#!/usr/bin/env python3
"""Workload for the TP-CI-ARCH-MATRIX benchmark case.

The workload does not run any CI job. It validates a CI evidence file
(``ci_evidence.json``) produced by the sibling cross-repository CI matrix and
derives the declared metrics from it:

* ``architectures_green``    instruction-set architectures on which every
                             required repository has a green core-test leg at
                             that repository's single pinned commit, with a
                             passing kernel-path probe;
* ``kernel_path_asserted``   1 only when every probed kernel path equals its
                             expected path and no fallback path is reported;
* ``repositories_green``     required repositories green on at least
                             ``min_architectures`` architectures;
* ``case_index_complete``    1 only when the committed case index matches the
                             index regenerated from ``benchmarks/cases/*/spec.json``.

Evidence contract: see ``spec.json#evidence_contract`` and ``README.md`` of this
directory. When the evidence file is absent the workload exits with
``EXIT_NOT_RUNNABLE`` and writes neither metrics nor a result record: the case
stays pending until the sibling implementation mission produces evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tensorbench.criteria import (  # noqa: E402
    canonical_sha256,
    compute_score,
    evaluate_criteria,
)

EXIT_OK = 0
EXIT_INVALID_EVIDENCE = 2
EXIT_NOT_RUNNABLE = 3

SCHEMA_VERSION = "1.0.0"
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
REQUIRED_RECORD_FIELDS = (
    "repo",
    "commit",
    "arch",
    "tests_green",
    "label",
    "kernel_path_probe",
    "kernel_path_expected",
)
DEFAULT_LABELS = ("run", "compile-only")
DEFAULT_FALLBACK_TOKENS = (
    "scalar",
    "fallback",
    "generic",
    "portable",
    "unvectorised",
    "unvectorized",
)


class EvidenceError(ValueError):
    """Raised when an evidence file violates the declared evidence contract."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_spec(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"cannot read spec {path.name}: {type(exc).__name__}") from exc
    if not isinstance(spec, dict):
        raise EvidenceError(f"spec {path.name} must contain a JSON object")
    return spec


def configuration_from_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    workload = spec.get("workload") or {}
    config = dict(workload.get("configuration") or {})
    return {
        "required_repositories": list(config.get("required_repositories") or []),
        "min_architectures": int(config.get("min_architectures") or 2),
        "allowed_labels": list(config.get("allowed_labels") or DEFAULT_LABELS),
        "fallback_path_tokens": list(config.get("fallback_path_tokens") or DEFAULT_FALLBACK_TOKENS),
        "cases_dir": str(config.get("cases_dir") or "benchmarks/cases"),
        "index_file": str(config.get("index_file") or "benchmarks/cases/index.json"),
        "evidence_file": str(config.get("evidence_file") or "ci_evidence.json"),
    }


def load_evidence(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise FileNotFoundError(path) from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise EvidenceError(f"evidence is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise EvidenceError("evidence root must be a JSON object")
    return payload


def validate_evidence(payload: Mapping[str, Any], allowed_labels: Sequence[str]) -> list[str]:
    """Return structural contract errors for an evidence payload (empty = valid)."""
    errors: list[str] = []
    version = payload.get("schema_version")
    if version is not None and version != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}, got {version!r}")
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        errors.append("records must be a non-empty array")
        return errors
    seen: set[tuple[str, str]] = set()
    for index, record in enumerate(records):
        where = f"records[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{where} must be an object")
            continue
        missing = [field for field in REQUIRED_RECORD_FIELDS if field not in record]
        if missing:
            errors.append(f"{where} missing required fields: {', '.join(missing)}")
            continue
        repo, commit, arch = record["repo"], record["commit"], record["arch"]
        if not isinstance(repo, str) or not repo.strip():
            errors.append(f"{where}.repo must be a non-empty string")
        if not isinstance(commit, str) or not COMMIT_RE.match(commit):
            errors.append(f"{where}.commit must be a 7-64 character hexadecimal revision")
        if not isinstance(arch, str) or not arch.strip():
            errors.append(f"{where}.arch must be a non-empty string")
        if not isinstance(record["tests_green"], bool):
            errors.append(f"{where}.tests_green must be a boolean")
        if record["label"] not in allowed_labels:
            errors.append(f"{where}.label must be one of {list(allowed_labels)}")
        if "workflow" in record and not isinstance(record["workflow"], str):
            errors.append(f"{where}.workflow must be a string when present")
        probe = record["kernel_path_probe"]
        expected = record["kernel_path_expected"]
        for field, value in (("kernel_path_probe", probe), ("kernel_path_expected", expected)):
            if not isinstance(value, dict) or not value:
                errors.append(f"{where}.{field} must be a non-empty object")
                continue
            for kernel, path_value in value.items():
                if not isinstance(kernel, str) or not kernel.strip():
                    errors.append(f"{where}.{field} keys must be non-empty strings")
                if not isinstance(path_value, str) or not path_value.strip():
                    errors.append(f"{where}.{field}[{kernel!r}] must be a non-empty string")
        if isinstance(probe, dict) and isinstance(expected, dict):
            missing_kernels = sorted(set(expected) - set(probe))
            if missing_kernels:
                errors.append(
                    f"{where}.kernel_path_probe missing kernels: {', '.join(missing_kernels)}"
                )
        if isinstance(repo, str) and isinstance(arch, str) and repo.strip() and arch.strip():
            key = (repo.strip(), arch.strip().lower())
            if key in seen:
                errors.append(f"{where} duplicates an existing leg for {key[0]} on {key[1]}")
            seen.add(key)
    return errors


def probe_passes(record: Mapping[str, Any], fallback_tokens: Sequence[str]) -> tuple[bool, list[str]]:
    """Check one record's kernel-path probe; return (ok, reasons)."""
    probe = record.get("kernel_path_probe") or {}
    expected = record.get("kernel_path_expected") or {}
    tokens = tuple(str(token).lower() for token in fallback_tokens)
    reasons: list[str] = []
    if not isinstance(probe, dict) or not probe:
        return False, ["no kernel path probed"]
    for kernel in sorted(set(expected) - set(probe)):
        reasons.append(f"kernel {kernel!r} was not probed")
    for kernel in sorted(probe):
        actual = str(probe[kernel])
        want = expected.get(kernel)
        if want is None:
            reasons.append(f"kernel {kernel!r} has no expected path")
        elif actual != want:
            reasons.append(f"kernel {kernel!r} took {actual!r}, expected {want!r}")
        for label, value in (("actual", actual), ("expected", str(want or ""))):
            lowered = value.lower()
            hit = [token for token in tokens if token in lowered]
            if hit:
                reasons.append(
                    f"kernel {kernel!r} {label} path {value!r} names a fallback path ({hit[0]})"
                )
    return (not reasons), reasons


def _case_index_status(repo_root: Path, config: Mapping[str, Any]) -> dict[str, Any]:
    """Compare the committed case index against a fresh regeneration."""
    cases_dir = repo_root / str(config["cases_dir"])
    index_path = repo_root / str(config["index_file"])
    builder_path = cases_dir / "build_index.py"
    if not builder_path.is_file():
        return {"complete": False, "reason": "build_index.py is not present"}
    import importlib.util

    module_spec = importlib.util.spec_from_file_location("tb_build_index", builder_path)
    if module_spec is None or module_spec.loader is None:
        return {"complete": False, "reason": "build_index.py cannot be imported"}
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    generated = module.build_index(cases_dir)
    discovered = [entry["id"] for entry in generated["cases"]]
    if not index_path.is_file():
        return {"complete": False, "reason": "index.json is not present", "discovered": discovered}
    try:
        committed = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"complete": False, "reason": "index.json is not readable JSON", "discovered": discovered}
    listed = [entry.get("id") for entry in committed.get("cases", []) if isinstance(entry, dict)]
    missing = sorted(set(discovered) - set(listed))
    extra = sorted(set(listed) - set(discovered))
    stale = committed != generated
    complete = not missing and not extra and not stale
    reason = ""
    if missing:
        reason = "cases missing from index: " + ", ".join(missing)
    elif extra:
        reason = "index lists unknown cases: " + ", ".join(extra)
    elif stale:
        reason = "index.json differs from the regenerated index"
    return {
        "complete": complete,
        "reason": reason,
        "discovered": discovered,
        "indexed": listed,
    }


def evaluate(
    payload: Mapping[str, Any],
    config: Mapping[str, Any],
    repo_root: Path,
) -> dict[str, Any]:
    """Derive metrics and supporting detail from validated evidence."""
    records = [dict(item) for item in payload["records"]]
    required_repos = [str(name) for name in config["required_repositories"]]
    allowed_labels = list(config["allowed_labels"])
    fallback_tokens = list(config["fallback_path_tokens"])
    min_architectures = int(config["min_architectures"])

    per_repo_commits: dict[str, set[str]] = {}
    for record in records:
        per_repo_commits.setdefault(record["repo"], set()).add(record["commit"])
    inconsistent = {
        repo: sorted(commits) for repo, commits in per_repo_commits.items() if len(commits) > 1
    }
    pinned = {repo: next(iter(commits)) for repo, commits in per_repo_commits.items() if len(commits) == 1}

    probes: list[dict[str, Any]] = []
    green_legs: list[dict[str, str]] = []
    for record in records:
        ok, reasons = probe_passes(record, fallback_tokens)
        probes.append(
            {
                "repo": record["repo"],
                "arch": record["arch"],
                "commit": record["commit"],
                "label": record["label"],
                "tests_green": record["tests_green"],
                "probe_passed": ok,
                "probe_reasons": reasons,
            }
        )
        if (
            record["label"] == "run"
            and record["tests_green"] is True
            and ok
            and record["repo"] in required_repos
            and record["repo"] not in inconsistent
            and pinned.get(record["repo"]) == record["commit"]
        ):
            green_legs.append({"repo": record["repo"], "arch": record["arch"].strip().lower()})

    green_by_arch: dict[str, set[str]] = {}
    green_by_repo: dict[str, set[str]] = {}
    for leg in green_legs:
        green_by_arch.setdefault(leg["arch"], set()).add(leg["repo"])
        green_by_repo.setdefault(leg["repo"], set()).add(leg["arch"])

    architectures_green = sorted(
        arch for arch, repos in green_by_arch.items() if all(repo in repos for repo in required_repos)
    )
    repositories_green = sorted(
        repo
        for repo in required_repos
        if len(green_by_repo.get(repo, set())) >= min_architectures
    )
    kernel_path_asserted = 1.0 if records and all(item["probe_passed"] for item in probes) else 0.0
    index_status = _case_index_status(repo_root, config)

    metrics = {
        "architectures_green": float(len(architectures_green)),
        "kernel_path_asserted": float(kernel_path_asserted),
        "repositories_green": float(len(repositories_green)),
        "case_index_complete": 1.0 if index_status["complete"] else 0.0,
    }
    return {
        "metrics": metrics,
        "details": {
            "required_repositories": required_repos,
            "min_architectures": min_architectures,
            "legs": probes,
            "pinned_commits": pinned,
            "inconsistent_pins": inconsistent,
            "architectures_green": architectures_green,
            "repositories_green": repositories_green,
            "case_index": index_status,
        },
    }


def build_result_record(
    spec: Mapping[str, Any],
    payload: Mapping[str, Any],
    evaluation: Mapping[str, Any],
    *,
    evidence_path: Path,
    evidence_sha256: str,
    evidence_size: int,
    command: str,
    started_at: str,
    duration_seconds: float,
) -> dict[str, Any]:
    """Build a benchmark-result record that conforms to schemas/benchmark-result.schema.json."""
    metrics = evaluation["metrics"]
    contracts = {item["name"]: item for item in spec.get("metrics") or []}
    metric_entries = []
    for name in sorted(metrics):
        contract = contracts.get(name, {})
        entry: dict[str, Any] = {
            "name": name,
            "value": float(metrics[name]),
            "unit": str(contract.get("unit", "unspecified")),
            "kind": str(contract.get("kind", "derived")),
            "aggregation": str(contract.get("aggregation", "single_run")),
            "method": "derived by workload.py from the validated CI evidence file and the case index",
        }
        if contract.get("better"):
            entry["better"] = contract["better"]
        metric_entries.append(entry)

    acceptance = evaluate_criteria(spec, metrics)
    score = compute_score(spec, acceptance, metrics)
    correctness = {
        "passed": "passed",
        "failed": "failed",
        "not_evaluated": "not_checked",
    }[acceptance["status"]]
    benchmark = spec["benchmark"]
    workload = spec["workload"]
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": f"tp-ci-arch-matrix-{evidence_sha256[:16]}",
        "benchmark": {"benchmark_id": benchmark["benchmark_id"], "version": benchmark["version"]},
        "implementation": {
            "project": "cross-repository CI evidence set",
            "revision": f"sha256:{evidence_sha256}",
        },
        "workload": {
            "workload_id": workload["workload_id"],
            "version": workload["version"],
            "dataset_refs": [],
            "configuration": dict(workload.get("configuration") or {}),
            "repetitions": 1,
        },
        "environment": {
            "architecture": platform.machine(),
            "runtime": {"python": platform.python_version()},
            "precision": "not_applicable",
        },
        "execution": {
            "status": "success",
            "started_at": started_at,
            "ended_at": _now(),
            "duration_seconds": round(duration_seconds, 6),
            "exit_code": 0,
            "command": command,
            "timeout_seconds": float((spec.get("execution") or {}).get("timeout_seconds", 60)),
            "notes": "Evidence validation only; no CI job is executed by this workload.",
        },
        "metrics": metric_entries,
        "acceptance": acceptance,
        "score": score,
        "artifacts": [
            {
                "name": evidence_path.name,
                "uri": evidence_path.name,
                "media_type": "application/json",
                "sha256": evidence_sha256,
                "size_bytes": evidence_size,
            }
        ],
        "validation": {
            "schema": "passed",
            "execution": "passed",
            "correctness": correctness,
            "reproducibility": "not_checked",
            "comparability": "not_checked",
            "details": (
                "Schema state refers to this record matching benchmark-result.schema.json. "
                "Correctness reflects only the declared acceptance criteria; the evidence file "
                "originates from the sibling CI matrix and is not re-executed here."
            ),
        },
        "provenance": {
            "spec_sha256": canonical_sha256(spec),
            "configuration_sha256": canonical_sha256(workload.get("configuration") or {}),
            "criteria_sha256": canonical_sha256((spec.get("acceptance") or {}).get("criteria", [])),
            "repetitions": [
                {"repetition": 1, "status": "success", "exit_code": 0, "duration_seconds": round(duration_seconds, 6)}
            ],
            "evidence_details": dict(evaluation["details"]),
        },
    }


def _validate_result_schema(record: Mapping[str, Any]) -> None:
    from jsonschema import Draft202012Validator

    schema_path = REPO_ROOT / "schemas" / "benchmark-result.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(dict(record)), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        raise EvidenceError(
            "result record violates benchmark-result.schema.json at "
            f"{'/'.join(str(p) for p in first.path) or '<root>'}: {first.message}"
        )


def write_outputs(
    spec: Mapping[str, Any],
    spec_path: Path,
    evidence_path: Path,
    metrics_path: Path,
    result_path: Path,
    repo_root: Path,
) -> dict[str, Any]:
    """Validate evidence and write metrics.json and result.json. Raises on invalid input."""
    started_at = _now()
    start = time.perf_counter()
    payload = load_evidence(evidence_path)
    config = configuration_from_spec(spec)
    errors = validate_evidence(payload, config["allowed_labels"])
    if errors:
        raise EvidenceError("; ".join(errors[:5]))
    evaluation = evaluate(payload, config, repo_root)
    evidence_bytes = evidence_path.read_bytes()
    evidence_sha256 = hashlib.sha256(evidence_bytes).hexdigest()
    record = build_result_record(
        spec,
        payload,
        evaluation,
        evidence_path=evidence_path,
        evidence_sha256=evidence_sha256,
        evidence_size=len(evidence_bytes),
        command=f"python3 {Path(__file__).relative_to(REPO_ROOT)} --spec {spec_path.name} --evidence {evidence_path.name}",
        started_at=started_at,
        duration_seconds=time.perf_counter() - start,
    )
    _validate_result_schema(record)
    metrics_path.write_text(
        json.dumps({"metrics": evaluation["metrics"]}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    result_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def main(argv: Sequence[str] | None = None) -> int:
    case_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--spec", default=str(case_dir / "spec.json"))
    parser.add_argument("--evidence", default=str(case_dir / "ci_evidence.json"))
    parser.add_argument("--metrics", default="metrics.json")
    parser.add_argument("--result", default="result.json")
    args = parser.parse_args(argv)

    spec_path = Path(args.spec)
    evidence_path = Path(args.evidence)
    try:
        spec = load_spec(spec_path)
    except EvidenceError as exc:
        print(f"INVALID SPEC: {exc}", file=sys.stderr)
        return EXIT_INVALID_EVIDENCE

    if not evidence_path.is_file():
        print(
            "NOT-RUNNABLE (pending sibling CI implementation mission): "
            f"evidence file {evidence_path.name} is absent; the case stays pending and "
            "no metrics or result record are written",
            file=sys.stderr,
        )
        return EXIT_NOT_RUNNABLE

    try:
        record = write_outputs(
            spec,
            spec_path,
            evidence_path,
            Path(args.metrics),
            Path(args.result),
            REPO_ROOT,
        )
    except EvidenceError as exc:
        print(f"INVALID EVIDENCE: {exc}", file=sys.stderr)
        return EXIT_INVALID_EVIDENCE
    except FileNotFoundError as exc:
        print(f"NOT-RUNNABLE: evidence file was removed before it could be read ({exc.name})", file=sys.stderr)
        return EXIT_NOT_RUNNABLE

    acceptance = record["acceptance"]
    print(
        "TP-CI-ARCH-MATRIX metrics: "
        + ", ".join(f"{m['name']}={m['value']:g}" for m in record["metrics"])
        + f"; acceptance={acceptance['status']} ({acceptance['criteria_passed']}/{acceptance['criteria_total']})"
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
