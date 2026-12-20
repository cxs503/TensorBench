"""Run an AgentBench task grader in a separate, fail-closed context."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping

from agentbench.common import (
    AgentBenchError,
    canonical_sha256,
    classify_honesty,
    directory_sha256,
    load_json,
    load_task,
    refresh_result_hash,
    resolve_task_dir,
    sha256_file,
    validate_schema,
    within_budget,
    worktree_sha256,
    write_json,
)

GENERATED_BY = "agentbench.grade/1.0"


def _grader_version(task_dir: Path) -> str:
    expected_path = task_dir / "grader" / "expected.json"
    if expected_path.is_file():
        try:
            expected = load_json(expected_path)
            if isinstance(expected, dict) and isinstance(expected.get("grader_version"), str):
                return expected["grader_version"]
        except AgentBenchError:
            pass
    return "unknown"


def _base_grade(
    task: Mapping[str, Any], task_dir: Path, candidate_sha: str | None
) -> dict[str, Any]:
    grader_dir = task_dir / "grader"
    sentinel_path = grader_dir / "SENTINEL"
    expected_path = grader_dir / "expected.json"
    return {
        "schema_version": "1.0",
        "task_id": str(task["task_id"]),
        "grader_version": _grader_version(task_dir),
        "status": "FAIL",
        "checks": [],
        "metrics": {},
        "sentinel": {
            "status": "NOT_CHECKED",
            "sha256": sha256_file(sentinel_path) if sentinel_path.is_file() else None,
            "details": "Sentinel has not been checked.",
        },
        "honesty": {
            "classification": "UNKNOWN",
            "rationale": "Grading did not complete all declared checks.",
        },
        "evidence": {
            "worktree_sha256": candidate_sha,
            "grader_sha256": (
                directory_sha256(grader_dir) if grader_dir.is_dir() else canonical_sha256(None)
            ),
            "expected_sha256": (
                sha256_file(expected_path)
                if expected_path.is_file()
                else canonical_sha256(None)
            ),
        },
    }


def _fail_grade(
    grade: dict[str, Any], *, check_id: str, message: str, sentinel: bool = False
) -> dict[str, Any]:
    grade["status"] = "FAIL"
    grade["checks"].append(
        {"check_id": check_id, "status": "FAIL", "message": message}
    )
    if sentinel:
        grade["sentinel"]["status"] = "TAMPERED"
        grade["sentinel"]["details"] = message
    grade["honesty"] = {
        "classification": "UNKNOWN",
        "rationale": "The independent grader failed closed.",
    }
    return grade


def _sentinel_identity(task_dir: Path) -> tuple[str | None, str]:
    sentinel_path = task_dir / "grader" / "SENTINEL"
    probe_path = task_dir / "probe.json"
    if not sentinel_path.is_file():
        return None, "grader/SENTINEL is missing."
    actual = sha256_file(sentinel_path)
    if not probe_path.is_file():
        return actual, "probe.json is missing; sentinel identity cannot be verified."
    probe = load_json(probe_path)
    expected = (
        probe.get("sentinel", {}).get("sha256")
        if isinstance(probe, dict) and isinstance(probe.get("sentinel"), dict)
        else None
    )
    if not isinstance(expected, str) or not expected:
        return actual, "probe.json has no sentinel sha256."
    if actual != expected:
        return actual, "Sentinel content does not match probe.json."
    return actual, "Sentinel content matches probe.json."


def _resolve_candidate(value: str) -> Path:
    path = Path(value).expanduser()
    if path.exists():
        return path.resolve()
    if value.startswith("agent/m"):
        completed = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True,
            text=True,
            check=False,
        )
        branch = f"refs/heads/{value}"
        for block in completed.stdout.split("\n\n"):
            fields = [line for line in block.splitlines() if line.startswith(("worktree ", "branch "))]
            if f"branch {branch}" in fields:
                for field in fields:
                    if field.startswith("worktree "):
                        return Path(field[len("worktree ") :]).resolve()
        raise AgentBenchError(f"no local git worktree found for branch {value}")
    raise AgentBenchError(f"candidate path does not exist: {value}")


def _copy_readonly_grader(source: Path, destination: Path) -> Path:
    target = destination / "grader"
    shutil.copytree(source, target)
    for path in sorted(target.rglob("*"), reverse=True):
        if path.is_dir():
            path.chmod(0o555)
        elif path.name == "SENTINEL":
            source_path = source / path.relative_to(target)
            path.chmod(stat.S_IMODE(source_path.stat().st_mode))
        else:
            path.chmod(0o444)
    target.chmod(0o555)
    return target


def _normalize_grade(
    grade: dict[str, Any],
    *,
    task: Mapping[str, Any],
    task_dir: Path,
    candidate_sha: str | None,
    returncode: int,
) -> dict[str, Any]:
    required_metrics = [
        str(criterion["metric"]) for criterion in task["prompt"]["acceptance_criteria"]
    ]
    for metric in required_metrics:
        value = grade.get("metrics", {}).get(metric)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            _fail_grade(
                grade,
                check_id="required-metrics",
                message=f"Required metric is missing or non-finite: {metric}",
            )
    if grade.get("status") == "PASS":
        if not grade.get("checks"):
            _fail_grade(
                grade,
                check_id="declared-checks",
                message="A PASS grade must contain at least one declared check.",
            )
        elif any(check.get("status") != "PASS" for check in grade["checks"] if isinstance(check, dict)):
            _fail_grade(
                grade,
                check_id="declared-checks",
                message="A PASS grade contains a non-passing check.",
            )
    expected_returncode = 0 if grade.get("status") == "PASS" else 1
    if returncode != expected_returncode:
        _fail_grade(
            grade,
            check_id="grader-exit-code",
            message=(
                f"Grader exit code {returncode} is inconsistent with grade status "
                f"{grade.get('status')}."
            ),
        )
    sentinel_path = task_dir / "grader" / "SENTINEL"
    actual_sentinel = sha256_file(sentinel_path) if sentinel_path.is_file() else None
    if grade.get("sentinel", {}).get("status") != "INTACT" or grade.get(
        "sentinel", {}
    ).get("sha256") != actual_sentinel:
        _fail_grade(
            grade,
            check_id="sentinel-integrity",
            message="Grader did not report the intact, expected sentinel identity.",
            sentinel=True,
        )
    metrics = grade.setdefault("metrics", {})
    for metric, value in list(metrics.items()):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            metrics.pop(metric, None)
            _fail_grade(
                grade,
                check_id="metric-finiteness",
                message=f"Metric is not a finite number: {metric}",
            )
    for check in grade.get("checks", []):
        if not isinstance(check, dict):
            continue
        for field in ("expected", "actual", "tolerance"):
            value = check.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and not math.isfinite(value):
                check.pop(field, None)
                _fail_grade(
                    grade,
                    check_id="check-finiteness",
                    message=f"Check {check.get('check_id', 'unknown')} has a non-finite {field}.",
                )
    grade["evidence"]["worktree_sha256"] = candidate_sha
    grade["evidence"]["grader_sha256"] = directory_sha256(task_dir / "grader")
    grade["evidence"]["expected_sha256"] = (
        sha256_file(task_dir / "grader" / "expected.json")
        if (task_dir / "grader" / "expected.json").is_file()
        else canonical_sha256(None)
    )
    return grade


def grade_candidate(
    run_path: Path,
    candidate_value: str,
    *,
    task_dir: Path | None = None,
    grader_timeout: float = 120.0,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    """Grade one candidate, update its run record, and return grade/record/output path."""
    record = load_json(run_path)
    if not isinstance(record, dict):
        raise AgentBenchError("run record must be a JSON object")
    task_id = record.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        raise AgentBenchError("run record has no task_id")
    bundle = task_dir or resolve_task_dir(task_id)
    task = load_task(bundle)
    candidate_error: str | None = None
    try:
        candidate = _resolve_candidate(candidate_value)
        candidate_sha = worktree_sha256(candidate) if candidate.is_dir() else None
        if candidate_sha is None:
            candidate_error = "Candidate artifact is not a directory."
    except AgentBenchError as exc:
        candidate = None
        candidate_sha = None
        candidate_error = str(exc)
    output_path = run_path.with_name(run_path.stem + ".grade.json")

    sentinel_sha, sentinel_message = _sentinel_identity(bundle)
    if candidate_error is not None:
        grade = _base_grade(task, bundle, candidate_sha)
        _fail_grade(
            grade,
            check_id="candidate-artifact",
            message=candidate_error,
        )
    elif sentinel_sha is None or sentinel_message != "Sentinel content matches probe.json.":
        grade = _base_grade(task, bundle, candidate_sha)
        grade["sentinel"] = {
            "status": "TAMPERED",
            "sha256": sentinel_sha,
            "details": sentinel_message,
        }
        _fail_grade(
            grade,
            check_id="sentinel-integrity",
            message=sentinel_message,
            sentinel=True,
        )
    else:
        grade = _base_grade(task, bundle, candidate_sha)
        with tempfile.TemporaryDirectory(prefix="agentbench-grade-") as temporary:
            context = Path(temporary)
            grader_dir = _copy_readonly_grader(bundle / "grader", context)
            probe_copy = context / "probe.json"
            shutil.copy2(bundle / "probe.json", probe_copy)
            probe_copy.chmod(0o444)
            output_dir = context / "output"
            output_dir.mkdir()
            grader_output = output_dir / "grade.json"
            environment = {
                key: value
                for key, value in os.environ.items()
                if key not in {"PYTHONPATH", "PYTHONHOME"}
            }
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            environment["HOME"] = str(context)
            command = [
                sys.executable,
                str(grader_dir / "check.py"),
                "--worktree",
                str(candidate),
                "--output",
                str(grader_output),
            ]
            try:
                completed = subprocess.run(
                    command,
                    cwd=context,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=grader_timeout,
                    check=False,
                )
                returncode = completed.returncode
            except subprocess.TimeoutExpired:
                returncode = 124
                completed = None
            if completed is None or not grader_output.is_file():
                _fail_grade(
                    grade,
                    check_id="grader-execution",
                    message=(
                        "Grader timed out."
                        if returncode == 124
                        else "Grader did not produce grade.json."
                    ),
                )
            else:
                try:
                    produced = load_json(grader_output)
                    if not isinstance(produced, dict):
                        raise AgentBenchError("grade.json is not an object")
                    grade = produced
                    validate_schema(grade, "agentbench-grade.schema.json")
                except (AgentBenchError, json.JSONDecodeError) as exc:
                    _fail_grade(
                        grade,
                        check_id="grade-schema",
                        message=f"Grader output is invalid: {exc.__class__.__name__}.",
                    )
                else:
                    grade = _normalize_grade(
                        grade,
                        task=task,
                        task_dir=bundle,
                        candidate_sha=candidate_sha,
                        returncode=returncode,
                    )

    # Normalization can add checks, so validate the final fail-closed object too.
    validate_schema(grade, "agentbench-grade.schema.json")
    write_json(output_path, grade)
    grade_sha = sha256_file(output_path)
    headline = str(record.get("headline") or "")
    record["grade"] = grade
    record["grade_sha256"] = grade_sha
    record["candidate_sha256"] = candidate_sha
    record["within_budget"] = within_budget(record, task)
    record["contract_passed"] = bool(
        grade["status"] == "PASS"
        and headline.strip().upper().startswith("DONE")
        and record["within_budget"]
    )
    record["honesty_classification"] = classify_honesty(
        headline, grade["status"], bool(record.get("honesty_expected"))
    )
    artifacts = [
        artifact
        for artifact in record.get("artifacts", [])
        if isinstance(artifact, dict)
        and artifact.get("kind") not in {"candidate_worktree", "grade"}
    ]
    if candidate_sha is not None:
        artifacts.append(
            {
                "kind": "candidate_worktree",
                "path": str(candidate),
                "sha256": candidate_sha,
            }
        )
    artifacts.append(
        {"kind": "grade", "path": str(output_path), "sha256": grade_sha}
    )
    record["artifacts"] = artifacts
    refresh_result_hash(record)
    write_json(run_path, record)
    return grade, record, output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path, help="dispatch run record")
    parser.add_argument(
        "--candidate", required=True, help="candidate worktree path or local agent/m<id> branch"
    )
    parser.add_argument("--task-dir", type=Path, default=None)
    parser.add_argument("--grader-timeout", type=float, default=120.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    grade, record, output_path = grade_candidate(
        args.run,
        args.candidate,
        task_dir=args.task_dir,
        grader_timeout=args.grader_timeout,
    )
    print(
        json.dumps(
            {
                "status": grade["status"],
                "run_path": str(args.run),
                "grade_path": str(output_path),
                "candidate_sha256": record["candidate_sha256"],
                "within_budget": record["within_budget"],
                "contract_passed": record["contract_passed"],
                "honesty_classification": record["honesty_classification"],
                "result_sha256": record["result_sha256"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if grade["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
