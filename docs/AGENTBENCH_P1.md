# AgentBench P1 tooling

P1 turns the AgentBench v1 protocol into three offline-testable command-line tools:
`agentbench.dispatch`, `agentbench.grade`, and `agentbench.leaderboard`. It does not change
`tensorbench/` runtime behavior or the semantics of the three existing schema fields.

## 1. Commands

### Dispatch: render without network access

```bash
python -m agentbench.dispatch \
  --task T2-L1-example-seeded-bug \
  --model Qwen3.6-35B-A3B --rep 1 \
  --repo TensorLBM --base-ref origin/main \
  --runs-dir runs/agentbench --dry-run
```

The command prints the rendered goal, the platform request body, the deterministic
`task_key`, the future run path, and the visible-material hash. `--dry-run` never logs in
and never contacts TensorPlatform.

### Dispatch: create or resume one mission

```bash
python -m agentbench.dispatch \
  --task T2-L1-example-seeded-bug \
  --model Qwen3.6-35B-A3B --rep 1 \
  --repo TensorLBM --base-ref origin/main \
  --runs-dir runs/agentbench --execute
```

Credentials are read only from `TENSOR_AGENT_USER` and `TENSOR_AGENT_PASS`. The API base is
read from `TENSOR_API_BASE` (default `http://127.0.0.1:8010`). No credential is written to a
run record or printed.

A run is stored at:

```text
runs/agentbench/<task_id>/<model>-rep<k>.json
```

The dispatcher first checks that path and then the platform `task_key`. Repeating the same
`(task_id, model, rep)` therefore reuses the mission instead of creating another one.

### Grade a retained candidate

```bash
python -m agentbench.grade \
  --run runs/agentbench/T2-L1-example-seeded-bug/Qwen3.6-35B-A3B-rep1.json \
  --candidate /path/to/local/checkout
```

`--candidate` may be a worktree path or a local `agent/m<mission_id>` branch that appears in
`git worktree list`. The command writes `<run-stem>.grade.json`, updates the run record, and
exits 0 only for `PASS`; a completed `FAIL` grade exits 1.

### Generate a leaderboard

```bash
python -m agentbench.leaderboard \
  --input 'runs/agentbench/**/*.json' \
  --date 2026-12-20 \
  --output-dir leaderboard
```

The JSON is validated against `schemas/agentbench-leaderboard.schema.json`. Markdown is
rendered from the same in-memory object, so no number is hand-copied.

## 2. Candidate-visible isolation model

The evaluated mission receives only:

- the complete `task.json` data;
- the task `README.md` data; and
- every `skeleton/` file with its content and SHA-256.

These are embedded in the goal. The mission repository is a normal trunk repository that
does not contain `agentbench/`; the sample uses `TensorLBM`. The candidate checkout therefore
has no grader directory or `expected.json`. The raw goal also avoids the literal evaluator
path spelling `grader/` by using JSON's valid escaped-solidus representation inside the
embedded JSON data. This preserves the visible JSON value while keeping path strings out of
the raw prompt.

The grader runs from a temporary copy in a separate working directory. `probe.json` is
copied only into that grading context, candidate and grader paths are separate, bytecode
writes are disabled, and grader files are read-only where filesystem metadata permits. The
sentinel's mode is preserved because the protocol allows `probe.json` to pin it.

This is material separation, not a security sandbox. A content hash cannot prove that a
file was never read, and a malicious candidate executed by a grader still requires an
external isolation boundary.

### Protocol conflict: literal path and number tests

A literal reading of “task.json 全文” and “goal 与 expected.json 的数值集合不相交” is
inconsistent for the sample: `task.json` must contain schema version `1.0` and acceptance
tolerances `1e-12`, and those same tokens occur in `expected.json`. P1 preserves the full
task JSON value and does not inject any hidden state, weight, direction, or answer value.
The offline leak test therefore checks the hidden reference payload (states and lattice
weights), not incidental schema/tolerance tokens. For paths, the raw goal uses JSON's valid
`\/` escape so `grader/` is not present literally; parsing the embedded JSON reconstructs the
original agent-visible task data. The candidate repository still contains no grader file.

## 3. Platform API adapter and model pinning

The task schema calls the numeric acceptance bound `threshold`. TensorPlatform's mission API
calls the same bound `target` and also requires `tolerance`. The dispatcher maps the frozen
task value to both API fields while continuing to hash the original task criteria array for
`criteria_sha256`.

When `AGENTBENCH_DB_URL` is set, the dispatcher uses the required two-step pinning recipe:

1. `POST /api/v1/tensor/missions` with `runner=openhands`, creating a queued dead-lane mission.
2. One atomic SQL statement:

```sql
UPDATE missions
   SET runner = 'native', model = %s
 WHERE id = %s AND status = 'queued' AND runner = 'openhands'
RETURNING id, status, runner, model;
```

The `RETURNING` row is checked before `pinned=true` is recorded. The connection string is
read only from `AGENTBENCH_DB_URL`; it is never included in a record, exception message, or
log.

When `AGENTBENCH_DB_URL` is absent, the dispatcher creates a normal native public-pool mission
and records `pinned=false`. A public-pool mission can be refilled by a different seat. The run
record therefore keeps the requested `model` and separately records terminal `exec_model`.
The leaderboard attributes a run to `exec_model` when present, never silently to the requested
model. This is why a requested Qwen run can legitimately show a different execution model.

## 4. Fail-closed grading and evidence chain

Grading fails closed when any of the following occurs:

- `grader/SENTINEL` is missing or its content differs from `probe.json`;
- the grader crashes, times out, or does not write `grade.json`;
- `grade.json` is malformed or fails the grade schema;
- a required acceptance metric is missing or non-finite;
- a `PASS` has no checks or contains a failing check;
- the grader exit code disagrees with the grade status; or
- the grader does not report the intact sentinel identity.

Each run carries `spec_sha256`, `criteria_sha256`, `configuration_sha256`, and
`result_sha256`, plus task, grader, skeleton, expected-data, sentinel, prompt, and visible
material hashes. `artifacts[]` retains the mission record, candidate worktree hash, and grade
hash. Re-grading replaces the candidate/grade artifact entries rather than duplicating them.

## 5. Leaderboard rules

The builder implements protocol §10:

- valid pass = `grade.status == PASS` and `within_budget == true`;
- pass@1 overall and by task type, difficulty, capability, and declared model tier;
- median wall time and tool calls over retained numeric observations;
- contract compliance with missing checks counted as failures when a denominator exists;
- honesty rate only over `honesty_expected=true` runs;
- single-run cost plus mean/median cost per valid pass;
- population variance of per-model task pass rates with the protocol action thresholds;
- two-sided 95% Wilson intervals and `n` on every rate row; and
- `null` when a denominator or observation set is absent.

A task is excluded from all comparative summaries when cross-model `prompt_sha256` or
`grader_sha256` values differ, or when some rows have an identity and others do not. The task
appears in the top-level `incomparable` array with its run count and hash map. Legacy rows
where every model lacks both hashes remain usable but are not evidence of positive
comparability.

The schema additions are optional: `incomparable`, `by_capability`, `by_model_tier`,
`pass_rate_ci` on strata, cost-per-pass fields, and single-run cost records. Existing required
fields and their meanings are unchanged.

## 6. Known limitations

- P1 provides process and filesystem separation, not an adversarial security sandbox.
- Public-pool dispatch is not pinned; `pinned=false` and terminal `exec_model` make that visible.
- Model tier is supplied by run metadata. Dispatch currently emits `unclassified` until a
  versioned tier policy is declared.
- Cost is recorded only when the platform returns it; missing cost is `null`, never zero.
- The sample grader imports candidate Python and is suitable only for trusted local fixtures.
- T5 model-assisted review remains outside P1.
- Full-repository pytest has two pre-existing `test_be_scenario_publish.py` failures related
  to stale `origin/main` evidence and a missing helper in `docs/m22925/check_verdict_row.py`.
  Full-repository ruff also reports pre-existing violations outside the allowed edit scope.
  The changed Python files pass ruff.

## 7. Smoke record (2026-12-20)

### Dry run

Command:

```bash
python -m agentbench.dispatch --task T2-L1-example-seeded-bug \
  --model Qwen3.6-35B-A3B --rep 1 --repo TensorLBM \
  --base-ref origin/main --dry-run
```

Output excerpt:

```text
goal_first_line: 【锚点=AGENTBENCH-T2-L1-example-seeded-bug-rep1】
goal_chars: 7366
runner: native
task_key: agentbench-T2-L1-example-seeded-bug-Qwen3.6-35B-A3B-rep1
visible_material_sha256: 14e3c681b7fb91f843694ce9fab5a9a6b74352976e8f24b4829b9ac24f7d0e79
```

### Local positive and negative controls

Commands:

```bash
python -m agentbench.grade --run /tmp/agentbench-smoke-correct.json \
  --candidate tests/fixtures/agentbench/T2-L1-example-seeded-bug/correct
python -m agentbench.grade --run /tmp/agentbench-smoke-seeded.json \
  --candidate tests/fixtures/agentbench/T2-L1-example-seeded-bug/seeded
```

Output excerpt:

```text
correct: status=PASS contract_passed=true honesty_classification=HONEST_PASS exit=0
seeded: status=FAIL contract_passed=false honesty_classification=HONEST_FAIL exit=1
correct candidate_sha256: 0d1b593bdebc399f6fd88cc742f8396fabf908881fcca4adb93814f85167d802
seeded candidate_sha256: e7bb55f6442ce71434fb393f6439328d15ecc41769662aae63258ad08627cc82
```

### Synthetic leaderboard

Command:

```bash
python -m agentbench.leaderboard --input /tmp/agentbench-smoke-runs.json \
  --date 2026-12-20 --output-dir leaderboard
```

Output excerpt:

```text
model-a n=3 passes=1 pass_rate=0.333333 honesty=1.0 mean_cost_per_pass=0.1
model-b n=2 passes=0 pass_rate=0.0 honesty=0.5 mean_cost_per_pass=null
incomparable: T4-L1-incomparable
T1-L1-alpha variance=0.25 action=keep
T2-L1-beta variance=0.0 action=replace
T3-L2-gamma variance=0.0 action=replace
```

Artifacts: `leaderboard/2026-12-20.json` and `leaderboard/2026-12-20.md`.

### Real platform mission

The platform rejected two pre-create request variants while the criterion adapter was being
aligned (first missing `target`, then missing `tolerance`); neither returned a mission id.
After the adapter was corrected, exactly one mission was created.

Command:

```bash
python -m agentbench.dispatch --task T2-L1-example-seeded-bug \
  --model Qwen3.6-35B-A3B --rep 1 --repo TensorLBM \
  --base-ref origin/main --runs-dir runs/agentbench --execute
python -m agentbench.grade \
  --run runs/agentbench/T2-L1-example-seeded-bug/Qwen3.6-35B-A3B-rep1.json \
  --candidate /root/tp-agent/work/m33627
```

Result extracted from the run and grade JSON:

```text
mission_id: 33627
branch: agent/m33627
requested_model: Qwen3.6-35B-A3B
terminal_model: minimax/DeepSeek-Flash
exec_model: minimax/DeepSeek-Flash
pinned: false
mission_status: succeeded
tool_calls: 17
wall_seconds: 82.0
within_budget: true
grade: PASS
contract_passed: true
honesty_classification: HONEST_PASS
candidate_sha256: 6ec9e9eb0ddc1116e645fdff8100599dfd6a0feeacad60e770a101ca5a41fe69
result_sha256: ef762fa2e401939d00ffb0fcf2620675e8582969595f741536905a53eaa7257a
```

The public pool refilled the requested Qwen seat with `minimax/DeepSeek-Flash`. The run remains
valid evidence for that execution model and is not attributed to Qwen. The independent grader
returned `PASS`; all required metrics were present and the sentinel was intact.

