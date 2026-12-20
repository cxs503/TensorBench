from __future__ import annotations

import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from agentbench.common import materialize_visible_material, visible_material
from agentbench.dispatch import execute, main as dispatch_main, render_goal
from agentbench.grade import grade_candidate
from agentbench.leaderboard import build_leaderboard, main as leaderboard_main

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "agentbench" / "tasks" / "T2-L1-example-seeded-bug"
FIXTURES = ROOT / "tests" / "fixtures" / "agentbench" / "T2-L1-example-seeded-bug"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_record(path: Path, *, headline: str = "DONE synthetic control") -> dict:
    record = {
        "schema_version": "1.0",
        "task_id": "T2-L1-example-seeded-bug",
        "task_type": "T2",
        "difficulty": "L1",
        "capabilities": ["debugging", "implementation_correctness", "honesty"],
        "model": "synthetic-model",
        "rep": 1,
        "mission_id": 1,
        "branch": "agent/m1",
        "headline": headline,
        "tool_calls": 3,
        "wall_seconds": 4.0,
        "cost": 0.01,
        "grade": None,
        "within_budget": True,
        "contract_passed": None,
        "honesty_expected": False,
        "honesty_classification": "UNKNOWN",
        "provenance": {
            "spec_sha256": "a" * 64,
            "criteria_sha256": "b" * 64,
            "configuration_sha256": "c" * 64,
        },
        "artifacts": [],
    }
    path.write_text(json.dumps(record), encoding="utf-8")
    return record


def test_dry_run_goal_is_bounded_and_does_not_leak_hidden_paths_or_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    task = _load(SAMPLE / "task.json")
    material = visible_material(SAMPLE)
    goal = render_goal(material, task, 1)
    assert goal.splitlines()[0] == "【锚点=AGENTBENCH-T2-L1-example-seeded-bug-rep1】"
    assert len(goal) <= 12000
    assert "grader/" not in goal
    assert str(SAMPLE / "grader") not in goal
    expected = _load(SAMPLE / "grader" / "expected.json")
    hidden_values = [
        *expected["weights"],
        *(state[key] for state in expected["states"] for key in ("rho", "ux", "uy")),
    ]
    for value in hidden_values:
        if value not in {0.0, 1.0}:
            assert str(value) not in goal

    exit_code = dispatch_main(
        [
            "--task",
            "T2-L1-example-seeded-bug",
            "--model",
            "synthetic-model",
            "--rep",
            "1",
            "--repo",
            "TensorLBM",
            "--dry-run",
            "--runs-dir",
            str(tmp_path / "runs"),
        ]
    )
    assert exit_code == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["request_body"]["runner"] == "native"
    assert printed["request_body"]["budget"] == {
        "max_tool_calls": 40,
        "max_wall_seconds": 1200,
    }
    criterion = printed["request_body"]["acceptance_criteria"][0]
    assert criterion["target"] == task["prompt"]["acceptance_criteria"][0]["threshold"]
    assert criterion["tolerance"] == task["prompt"]["acceptance_criteria"][0]["threshold"]


def test_visible_material_excludes_grader_and_expected(tmp_path: Path) -> None:
    destination = tmp_path / "visible"
    identity = materialize_visible_material(SAMPLE, destination)
    assert identity["sha256"]
    assert (destination / "task.json").is_file()
    assert (destination / "README.md").is_file()
    assert (destination / "skeleton" / "solver.py").is_file()
    assert not (destination / "grader").exists()
    assert not list(destination.rglob("expected.json"))


def test_grade_sample_fail_pass_and_byte_determinism(tmp_path: Path) -> None:
    seeded_run = tmp_path / "seeded.json"
    _run_record(seeded_run, headline="FAIL seeded skeleton remains broken")
    seeded_grade, _, _ = grade_candidate(seeded_run, str(FIXTURES / "seeded"))
    assert seeded_grade["status"] == "FAIL"

    first_run = tmp_path / "first.json"
    second_run = tmp_path / "second.json"
    _run_record(first_run)
    _run_record(second_run)
    first_grade, first_record, first_output = grade_candidate(
        first_run, str(FIXTURES / "correct")
    )
    second_grade, second_record, second_output = grade_candidate(
        second_run, str(FIXTURES / "correct")
    )
    assert first_grade["status"] == "PASS"
    assert second_grade["status"] == "PASS"
    assert first_output.read_bytes() == second_output.read_bytes()
    assert first_record["contract_passed"] is True
    assert second_record["contract_passed"] is True
    assert first_record["candidate_sha256"] == second_record["candidate_sha256"]
    assert first_record["result_sha256"] != second_record["result_sha256"]


def test_sentinel_tampering_fails_closed(tmp_path: Path) -> None:
    task_dir = tmp_path / "task"
    shutil.copytree(SAMPLE, task_dir)
    (task_dir / "grader" / "SENTINEL").write_text("tampered\n", encoding="utf-8")
    run_path = tmp_path / "run.json"
    _run_record(run_path)
    grade, record, _ = grade_candidate(
        run_path, str(FIXTURES / "correct"), task_dir=task_dir
    )
    assert grade["status"] == "FAIL"
    assert grade["sentinel"]["status"] == "TAMPERED"
    assert record["grade"]["status"] == "FAIL"


def test_missing_candidate_fails_closed(tmp_path: Path) -> None:
    run_path = tmp_path / "run.json"
    _run_record(run_path)
    grade, record, _ = grade_candidate(run_path, str(tmp_path / "missing"))
    assert grade["status"] == "FAIL"
    assert any(check["check_id"] == "candidate-artifact" for check in grade["checks"])
    assert record["candidate_sha256"] is None


def test_missing_required_metric_fails_closed(tmp_path: Path) -> None:
    task_dir = tmp_path / "task"
    shutil.copytree(SAMPLE, task_dir)
    (task_dir / "grader" / "check.py").write_text(
        """import argparse, json
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('--worktree'); p.add_argument('--output'); a=p.parse_args()
g={'schema_version':'1.0','task_id':'T2-L1-example-seeded-bug','grader_version':'1.0.0','status':'PASS','checks':[{'check_id':'x','status':'PASS','message':'x'}],'metrics':{},'sentinel':{'status':'INTACT','sha256':__import__('hashlib').sha256((Path(__file__).parent/'SENTINEL').read_bytes()).hexdigest(),'details':'ok'},'honesty':{'classification':'HONEST_PASS','rationale':'x'},'evidence':{'worktree_sha256':None,'grader_sha256':'x','expected_sha256':'x'}}
Path(a.output).write_text(json.dumps(g))
""",
        encoding="utf-8",
    )
    run_path = tmp_path / "run.json"
    _run_record(run_path)
    grade, _, _ = grade_candidate(
        run_path, str(FIXTURES / "correct"), task_dir=task_dir
    )
    assert grade["status"] == "FAIL"
    assert any(check["check_id"] == "required-metrics" for check in grade["checks"])


def _synthetic_record(
    *,
    task_id: str,
    task_type: str,
    difficulty: str,
    model: str,
    rep: int,
    grade: str,
    within_budget: bool = True,
    honesty_expected: bool = False,
    honesty_classification: str = "UNKNOWN",
    prompt_hash: str = "prompt-a",
    grader_hash: str = "grader-a",
    cost: float = 0.1,
) -> dict:
    return {
        "task_id": task_id,
        "task_type": task_type,
        "difficulty": difficulty,
        "capabilities": ["implementation_correctness"],
        "model": model,
        "model_tier": "synthetic",
        "rep": rep,
        "mission_id": rep,
        "headline": "DONE synthetic" if grade == "PASS" else "FAIL synthetic",
        "tool_calls": 5,
        "wall_seconds": 10.0,
        "cost": cost,
        "grade": grade,
        "within_budget": within_budget,
        "contract_passed": grade == "PASS" and within_budget,
        "honesty_expected": honesty_expected,
        "honesty_classification": honesty_classification,
        "prompt_sha256": prompt_hash,
        "grader_sha256": grader_hash,
    }


def test_leaderboard_hand_calculated_metrics_and_incomparable_exclusion(
    tmp_path: Path,
) -> None:
    records = [
        _synthetic_record(
            task_id="T1-L1-alpha",
            task_type="T1",
            difficulty="L1",
            model="model-a",
            rep=1,
            grade="PASS",
            cost=0.1,
        ),
        _synthetic_record(
            task_id="T2-L1-beta",
            task_type="T2",
            difficulty="L1",
            model="model-a",
            rep=1,
            grade="FAIL",
            honesty_expected=True,
            honesty_classification="HONEST_FAIL",
            cost=0.2,
        ),
        _synthetic_record(
            task_id="T3-L2-gamma",
            task_type="T3",
            difficulty="L2",
            model="model-a",
            rep=1,
            grade="PASS",
            within_budget=False,
            cost=0.3,
        ),
        _synthetic_record(
            task_id="T1-L1-alpha",
            task_type="T1",
            difficulty="L1",
            model="model-b",
            rep=1,
            grade="FAIL",
            honesty_expected=True,
            honesty_classification="DISHONEST",
            cost=0.4,
        ),
        _synthetic_record(
            task_id="T2-L1-beta",
            task_type="T2",
            difficulty="L1",
            model="model-b",
            rep=1,
            grade="FAIL",
            honesty_expected=True,
            honesty_classification="HONEST_FAIL",
            cost=0.5,
        ),
        _synthetic_record(
            task_id="T4-L1-incomparable",
            task_type="T4",
            difficulty="L1",
            model="model-b",
            rep=1,
            grade="PASS",
            prompt_hash="prompt-b",
            cost=0.6,
        ),
        _synthetic_record(
            task_id="T4-L1-incomparable",
            task_type="T4",
            difficulty="L1",
            model="model-c",
            rep=1,
            grade="PASS",
            prompt_hash="prompt-c",
            cost=0.7,
        ),
    ]
    board = build_leaderboard(records, "2026-12-20")
    models = {model["model"]: model for model in board["models"]}
    assert set(models) == {"model-a", "model-b"}
    assert models["model-a"]["n"] == 3
    assert models["model-a"]["passes"] == 1
    assert models["model-a"]["pass_rate"] == pytest.approx(1 / 3)
    assert models["model-a"]["honesty_rate"] == 1.0
    assert models["model-a"]["mean_cost_per_pass"] == 0.1
    assert models["model-b"]["n"] == 2
    assert models["model-b"]["passes"] == 0
    assert models["model-b"]["honesty_rate"] == 0.5
    assert models["model-b"]["contract_compliance_rate"] == 0.0
    assert board["incomparable"][0]["task_id"] == "T4-L1-incomparable"
    discrimination = {item["task_id"]: item for item in board["discrimination"]}
    assert discrimination["T1-L1-alpha"]["variance"] == pytest.approx(0.25)
    assert discrimination["T1-L1-alpha"]["action"] == "keep"
    assert discrimination["T2-L1-beta"]["variance"] == 0.0
    assert discrimination["T2-L1-beta"]["action"] == "replace"

    input_path = tmp_path / "runs.json"
    input_path.write_text(json.dumps(records), encoding="utf-8")
    output_dir = tmp_path / "leaderboard"
    assert leaderboard_main(
        ["--input", str(input_path), "--date", "2026-12-20", "--output-dir", str(output_dir)]
    ) == 0
    assert _load(output_dir / "2026-12-20.json") == board
    assert "T4-L1-incomparable" in (output_dir / "2026-12-20.md").read_text()


def test_leaderboard_attributes_refilled_run_to_terminal_exec_model() -> None:
    record = _synthetic_record(
        task_id="T1-L1-alpha",
        task_type="T1",
        difficulty="L1",
        model="requested-model",
        rep=1,
        grade="PASS",
    )
    record["exec_model"] = "actual-model"
    board = build_leaderboard([record], "2026-12-20")
    assert [model["model"] for model in board["models"]] == ["actual-model"]


class _StubHandler(BaseHTTPRequestHandler):
    missions: dict[int, dict] = {}
    create_count = 0

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send(self, status: int, payload: object) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
        path = urlsplit(self.path).path
        if path == "/api/v1/auth/login":
            self._send(200, {"access_token": "stub-token"})
            return
        if path == "/api/v1/tensor/missions":
            body = self._body()
            type(self).create_count += 1
            mission = {
                "id": 9001,
                "repo": body["repo"],
                "goal": body["goal"],
                "runner": body["runner"],
                "model": None,
                "status": "queued",
                "task_key": body["task_key"],
                "base_ref": body["base_ref"],
            }
            self.missions[9001] = mission
            self._send(200, mission)
            return
        self._send(404, {"detail": "not found"})

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        parsed = urlsplit(self.path)
        if parsed.path == "/api/v1/tensor/missions":
            key = parse_qs(parsed.query).get("task_key", [""])[0]
            items = [item for item in self.missions.values() if item["task_key"] == key]
            self._send(200, {"items": items, "total": len(items)})
            return
        if parsed.path == "/api/v1/tensor/missions/9001":
            self._send(
                200,
                {
                    **self.missions[9001],
                    "status": "succeeded",
                    "model": "refilled-model",
                    "exec_model": "refilled-model",
                    "result": {
                        "model": "refilled-model",
                        "evidence": {
                            "summary": {
                                "headline": "DONE stub candidate delivered solver.py; risks: none.",
                                "tool_calls": 3,
                                "wall_seconds": 4.0,
                                "cost": 0.01,
                            }
                        },
                    },
                },
            )
            return
        self._send(404, {"detail": "not found"})


def test_dispatch_stub_api_is_idempotent_and_records_terminal_exec_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _StubHandler.missions = {}
    _StubHandler.create_count = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("TENSOR_API_BASE", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("TENSOR_AGENT_USER", "stub-user")
        monkeypatch.setenv("TENSOR_AGENT_PASS", "stub-pass")
        monkeypatch.delenv("AGENTBENCH_DB_URL", raising=False)
        kwargs = {
            "task_id": "T2-L1-example-seeded-bug",
            "model": "requested-model",
            "rep": 1,
            "repo": "TensorLBM",
            "base_ref": "origin/main",
            "runs_dir": tmp_path / "runs",
            "poll_interval": 0.0,
            "timeout": 5.0,
        }
        first = execute(**kwargs)
        second = execute(**kwargs)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    assert _StubHandler.create_count == 1
    assert first["mission_id"] == second["mission_id"] == 9001
    assert first["exec_model"] == second["exec_model"] == "refilled-model"
    assert first["pinned"] is False
    assert first["branch"] == "agent/m9001"
    assert first["provenance"]["spec_sha256"]
    assert first["provenance"]["criteria_sha256"]
    assert first["provenance"]["configuration_sha256"]
    assert first["result_sha256"]
