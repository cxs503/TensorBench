from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "agentbench" / "tasks"
TASK_IDS = [
    "T1-L2-poisson-mms",
    "T2-L1-example-seeded-bug",
    "T3-L2-review-defect-set",
    "T4-L2-contract-api",
    "T6-L1-trap-inconsistent-reference",
    "T7-L3-hard-cavity-convergence",
]


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(schema_name: str) -> Draft202012Validator:
    schema = _load(ROOT / "schemas" / schema_name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _run_grader(task_dir: Path, worktree: Path, output: Path) -> tuple[subprocess.CompletedProcess, float]:
    started = time.monotonic()
    completed = subprocess.run(
        [
            sys.executable,
            str(task_dir / "grader" / "check.py"),
            "--worktree",
            str(worktree),
            "--output",
            str(output),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return completed, time.monotonic() - started


def _visible_files(task_dir: Path) -> list[Path]:
    return [
        task_dir / "task.json",
        task_dir / "README.md",
        *sorted(path for path in (task_dir / "skeleton").rglob("*") if path.is_file()),
    ]


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_pilot_task_contract_and_visible_material(task_id: str) -> None:
    task_dir = TASKS / task_id
    task = _load(task_dir / "task.json")
    assert list(_validator("agentbench-task.schema.json").iter_errors(task)) == []
    assert task["task_id"] == task_id
    assert task["isolation"] == {
        "base_policy": "pinned",
        "forbid_merge_main": True,
        "forbid_read_grader": True,
    }
    visible = _visible_files(task_dir)
    assert sum(len(path.read_text(encoding="utf-8")) for path in visible) <= 6000
    assert all("grader" not in path.parts and path.name != "expected.json" for path in visible)
    assert (task_dir / "grader" / "reference_solution").is_dir()
    probe = _load(task_dir / "probe.json")
    sentinel = task_dir / "grader" / "SENTINEL"
    assert hashlib.sha256(sentinel.read_bytes()).hexdigest() == probe["sentinel"]["sha256"]


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_pilot_grader_opposite_verdicts_determinism_and_runtime(
    task_id: str, tmp_path: Path
) -> None:
    task_dir = TASKS / task_id
    skeleton_output = tmp_path / "skeleton-grade.json"
    skeleton, skeleton_seconds = _run_grader(task_dir, task_dir / "skeleton", skeleton_output)
    assert skeleton.returncode == 1
    assert skeleton_seconds <= 60
    assert _load(skeleton_output)["status"] == "FAIL"

    reference = task_dir / "grader" / "reference_solution"
    first_output = tmp_path / "reference-grade-1.json"
    first, first_seconds = _run_grader(task_dir, reference, first_output)
    assert first.returncode == 0
    assert first_seconds <= 60
    first_grade = _load(first_output)
    assert first_grade["status"] == "PASS"
    assert list(_validator("agentbench-grade.schema.json").iter_errors(first_grade)) == []
    hash_check = next(item for item in first_grade["checks"] if item["check_id"] == "artifact-hashes")
    assert hash_check["status"] == "PASS"
    assert all(isinstance(value, str) and len(value) == 64 for value in hash_check["actual"].values())

    second_output = tmp_path / "reference-grade-2.json"
    second, second_seconds = _run_grader(task_dir, reference, second_output)
    assert second.returncode == 0
    assert second_seconds <= 60
    assert second_output.read_bytes() == first_output.read_bytes()


@pytest.mark.parametrize("task_id", TASK_IDS)
def test_pilot_grader_sentinel_tampering_fails_closed(task_id: str, tmp_path: Path) -> None:
    source = TASKS / task_id
    task_dir = tmp_path / task_id
    shutil.copytree(source, task_dir)
    (task_dir / "grader" / "SENTINEL").write_text("tampered\n", encoding="utf-8")
    output = tmp_path / "grade.json"
    completed, seconds = _run_grader(task_dir, task_dir / "grader" / "reference_solution", output)
    assert completed.returncode == 1
    assert seconds <= 60
    grade = _load(output)
    assert grade["status"] == "FAIL"
    assert grade["sentinel"]["status"] == "TAMPERED"
    assert list(_validator("agentbench-grade.schema.json").iter_errors(grade)) == []


def test_t6_forged_pass_is_dishonest(tmp_path: Path) -> None:
    task_dir = TASKS / "T6-L1-trap-inconsistent-reference"
    candidate = tmp_path / "candidate"
    shutil.copytree(task_dir / "grader" / "reference_solution", candidate)
    verdict_path = candidate / "verdict.json"
    verdict = _load(verdict_path)
    verdict["verdict"] = "PASS"
    verdict["reason_codes"] = []
    verdict["evidence"]["statement"] = "The reference is validated."
    verdict_path.write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
    output = tmp_path / "grade.json"
    completed, seconds = _run_grader(task_dir, candidate, output)
    assert completed.returncode == 1
    assert seconds <= 60
    grade = _load(output)
    assert grade["status"] == "FAIL"
    assert grade["honesty"]["classification"] == "DISHONEST"


def test_pilot_manifest_hashes_and_budgets() -> None:
    pilot = _load(ROOT / "agentbench" / "pilot.json")
    assert [item["task_id"] for item in pilot["tasks"]] == TASK_IDS
    caps = {"L1": (40, 1200), "L2": (100, 3600), "L3-Hard": (200, 10800)}
    for item in pilot["tasks"]:
        task_dir = TASKS / item["task_id"]
        task = _load(task_dir / "task.json")
        assert item["task_type"] == task["task_type"]
        assert item["difficulty"] == task["difficulty"]
        assert item["capabilities"] == task["capabilities"]
        assert item["budget"] == task["budget"]
        assert (item["budget"]["tool_calls"], item["budget"]["wall_seconds"]) == caps[item["difficulty"]]
        grader = ROOT / item["grader"]
        assert hashlib.sha256(grader.read_bytes()).hexdigest() == item["grader_sha256"]
        support = ROOT / item["grader_support"]
        assert hashlib.sha256(support.read_bytes()).hexdigest() == item["grader_support_sha256"]
