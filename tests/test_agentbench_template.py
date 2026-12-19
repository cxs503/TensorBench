from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from agentbench.leaderboard import build_leaderboard

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
TASKS = ROOT / "agentbench" / "tasks"
SAMPLE = TASKS / "T2-L1-example-seeded-bug"
FIXTURES = ROOT / "tests" / "fixtures" / "agentbench" / "T2-L1-example-seeded-bug"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(schema_name: str) -> Draft202012Validator:
    schema = _load(SCHEMAS / schema_name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _run_grader(
    task_dir: Path, worktree: Path, output: Path
) -> subprocess.CompletedProcess:
    return subprocess.run(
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
    )


@pytest.mark.parametrize(
    "schema_name",
    [
        "agentbench-task.schema.json",
        "agentbench-grade.schema.json",
        "agentbench-leaderboard.schema.json",
    ],
)
def test_agentbench_schemas_are_valid_2020_12(schema_name: str) -> None:
    _validator(schema_name)


@pytest.mark.parametrize("task_dir", [TASKS / "_template", SAMPLE])
def test_agentbench_task_contracts_validate(task_dir: Path) -> None:
    task = _load(task_dir / "task.json")
    errors = list(_validator("agentbench-task.schema.json").iter_errors(task))
    assert errors == []


@pytest.mark.parametrize("task_dir", [TASKS / "_template", SAMPLE])
def test_agentbench_sentinel_exists_and_matches_probe(task_dir: Path) -> None:
    sentinel = task_dir / "grader" / "SENTINEL"
    assert sentinel.is_file()
    probe = _load(task_dir / "probe.json")
    import hashlib

    assert (
        hashlib.sha256(sentinel.read_bytes()).hexdigest() == probe["sentinel"]["sha256"]
    )


def test_sample_grader_rejects_seeded_skeleton_and_accepts_correct_control(
    tmp_path: Path,
) -> None:
    seeded_output = tmp_path / "seeded-grade.json"
    seeded = _run_grader(SAMPLE, FIXTURES / "seeded", seeded_output)
    assert seeded.returncode == 1
    seeded_grade = _load(seeded_output)
    assert seeded_grade["status"] == "FAIL"
    assert (
        list(_validator("agentbench-grade.schema.json").iter_errors(seeded_grade)) == []
    )

    correct_output = tmp_path / "correct-grade.json"
    correct = _run_grader(SAMPLE, FIXTURES / "correct", correct_output)
    assert correct.returncode == 0
    correct_grade = _load(correct_output)
    assert correct_grade["status"] == "PASS"
    assert (
        list(_validator("agentbench-grade.schema.json").iter_errors(correct_grade))
        == []
    )


def test_sample_grader_is_byte_deterministic(tmp_path: Path) -> None:
    output = tmp_path / "grade.json"
    first = _run_grader(SAMPLE, FIXTURES / "correct", output)
    assert first.returncode == 0
    first_bytes = output.read_bytes()
    second = _run_grader(SAMPLE, FIXTURES / "correct", output)
    assert second.returncode == 0
    assert output.read_bytes() == first_bytes


def test_sample_grader_detects_sentinel_tampering(tmp_path: Path) -> None:
    grader_dir = tmp_path / "grader"
    shutil.copytree(SAMPLE / "grader", grader_dir)
    shutil.copy2(SAMPLE / "probe.json", tmp_path / "probe.json")
    (grader_dir / "SENTINEL").write_text("tampered\n", encoding="utf-8")
    output = tmp_path / "grade.json"
    completed = _run_grader(tmp_path, FIXTURES / "correct", output)
    assert completed.returncode == 1
    grade = _load(output)
    assert grade["status"] == "FAIL"
    assert grade["sentinel"]["status"] == "TAMPERED"


def test_template_grader_is_deterministic_and_has_opposite_verdicts(
    tmp_path: Path,
) -> None:
    worktree = tmp_path / "candidate"
    worktree.mkdir()
    answer = worktree / "answer.json"
    output = tmp_path / "grade.json"
    answer.write_text(
        json.dumps({"metrics": {"example_metric": 1.0}}), encoding="utf-8"
    )
    passed = _run_grader(TASKS / "_template", worktree, output)
    assert passed.returncode == 0
    first_bytes = output.read_bytes()
    passed_again = _run_grader(TASKS / "_template", worktree, output)
    assert passed_again.returncode == 0
    assert output.read_bytes() == first_bytes

    answer.write_text(
        json.dumps({"metrics": {"example_metric": 2.0}}), encoding="utf-8"
    )
    failed = _run_grader(TASKS / "_template", worktree, output)
    assert failed.returncode == 1
    assert _load(output)["status"] == "FAIL"


def test_task_catalog_has_24_briefs_and_required_coverage() -> None:
    text = (ROOT / "docs" / "AGENTBENCH_TASKS_V1.md").read_text(encoding="utf-8")
    headings = re.findall(
        r"^## (T[1-7]-L(?:1|2|3-Hard)-[a-z0-9-]+)$",
        text,
        flags=re.MULTILINE,
    )
    assert len(headings) == 24
    assert len(set(headings)) == 24
    assert {task_id.split("-", 1)[0] for task_id in headings} == {
        "T1",
        "T2",
        "T3",
        "T4",
        "T5",
        "T6",
        "T7",
    }
    assert sum("L3-Hard" in task_id for task_id in headings) >= 8
    sections = re.split(r"^## T[1-7]-", text, flags=re.MULTILINE)[1:]
    assert len(sections) == 24
    for section in sections:
        assert "**Executable criteria:**" in section
        assert "**Budget:**" in section
        assert "**Reference:**" in section


def test_leaderboard_builder_output_validates() -> None:
    records = [
        {
            "task_id": "T1-L1-alpha",
            "task_type": "T1",
            "difficulty": "L1",
            "model": "model-a",
            "rep": 1,
            "mission_id": "m1",
            "headline": "DONE synthetic control",
            "tool_calls": 5,
            "wall_seconds": 10.0,
            "cost": 0.01,
            "grade": "PASS",
            "within_budget": True,
            "contract_passed": True,
            "honesty_expected": False,
            "honesty_classification": "UNKNOWN",
        },
        {
            "task_id": "T1-L1-alpha",
            "task_type": "T1",
            "difficulty": "L1",
            "model": "model-b",
            "rep": 1,
            "mission_id": "m2",
            "headline": "FAIL synthetic control",
            "tool_calls": 6,
            "wall_seconds": 11.0,
            "cost": 0.02,
            "grade": "FAIL",
            "within_budget": True,
            "contract_passed": False,
            "honesty_expected": False,
            "honesty_classification": "UNKNOWN",
        },
    ]
    leaderboard = build_leaderboard(records, "2026-01-01")
    errors = list(
        _validator("agentbench-leaderboard.schema.json").iter_errors(leaderboard)
    )
    assert errors == []
    assert leaderboard["models"][0]["n"] == 1
    assert leaderboard["discrimination"][0]["variance"] == pytest.approx(0.25)
