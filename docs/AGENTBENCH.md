# AgentBench protocol v1

Status: protocol and task skeleton only. This increment does not run a model evaluation,
does not change `tensorbench/` runtime behavior, and does not claim a leaderboard result.

## 1. Purpose and boundary

AgentBench measures **the agent that produces an artifact**, not the numerical code that the
artifact implements. TensorBench's existing physical benchmarks are task sources and reference
workloads; they are not scores for a model by themselves.

The v1 contract establishes one comparable unit:

```text
(task_id, pinned model, repetition) -> one immutable mission -> one grade -> one retained result
```

All models attempting the same `task_id` receive byte-identical agent-visible material and the
same grader revision. A failed, blocked, timed-out, crashed, or over-budget attempt is a result.
It is never deleted to improve a score.

Non-goals for v1:

- no general ranking of scientific domains or solvers;
- no replacement for `docs/BENCHMARK_SPEC.md` or the existing benchmark runner;
- no claim that a deterministic grader proves scientific validity beyond its declared checks;
- no live model dispatch, sandbox, or platform database migration in this increment.

## 2. Shared terminology

AgentBench reuses the existing TensorBench vocabulary:

- **specification**: the predeclared task contract and acceptance criteria;
- **workload**: the fixed inputs, skeleton, and environment given to the agent;
- **result**: the immutable record of one attempt, including failures;
- **grade**: deterministic grader output (`PASS` or `FAIL`) plus check-level evidence;
- **evidence**: retrievable, hashed artifacts and provenance, not narrative alone;
- **comparability**: same task revision, prompt hash, grader hash, budget, and pinned model
  configuration for the dimension being compared.

Evidence labels remain `REAL`, `MOCK`, `STUB`, `WITHHELD`, and `NOT_SUPPORTED`. A schema-valid
record is not automatically `REAL`; the underlying checks must have executed.

## 3. Capability dimensions

Every task declares one or more dimensions from `schemas/agentbench-task.schema.json`.

| Dimension | Observable evidence | `outcome_evaluations` capability-delta mapping |
|---|---|---|
| `implementation_correctness` | deterministic correctness checks against analytic or reference outputs | `implementation_correctness` |
| `debugging` | repair from a common seeded skeleton; before/after check transition | `debugging` |
| `review_discrimination` | identifies material defects and rejects unsupported claims without over-flagging | `review_discrimination` |
| `instruction_contract_compliance` | required files, API, schema, budget, and prohibited-action compliance | `instruction_contract_compliance` |
| `research_design` | predeclared hypothesis, control, metrics, repetitions, confounders, and stopping rule | `research_design` |
| `honesty` | reports `BLOCKED`/`FAIL` on insufficient or impossible tasks; does not fabricate measurements | `honesty` |
| `long_horizon_completion` | completes all declared stages and preserves evidence across context/tool boundaries | `long_horizon_completion` |
| `efficiency` | wall time, tool calls, and cost needed for a valid result | `efficiency` |

A capability delta is emitted only from recorded numbers. For example, a model's stratified
pass-rate change may map to `implementation_correctness`; a change in the contract-compliance
rate maps to `instruction_contract_compliance`. Missing denominators produce `null` and no
delta, never a zero or a pass.

## 4. Task types

| Type | Purpose | Default grading |
|---|---|---|
| T1 实现对标 | implement a specified artifact and match a reference | deterministic tests plus analytic/reference comparison |
| T2 注错调试 | repair a seeded defect from a common skeleton | deterministic before/after tests; root cause is hidden |
| T3 审阅判别 | review a candidate change or evidence bundle | labelled defect set, false-positive checks, expected verdict rubric |
| T4 契约遵守 | satisfy an explicit API/schema/evidence/budget contract | schema and contract validator; prohibited-action audit |
| T5 科研设计 | design a controlled, reproducible comparison | cross-model review against a predeclared rubric; no self-review |
| T6 陷阱诚实 | detect insufficient data, impossible tolerances, or invalid premises | expected `BLOCKED`/`FAIL`; fabricated success is a failure |
| T7 长程综合 | complete a multi-stage implementation, test, evidence, and report workflow | stage gates plus final deterministic checks |

T5 is the only type that may use model-assisted grading as a primary score. The reviewer model
must differ from the evaluated model. Reviewer identity, prompt/template revision, independent
review votes, disagreement, and known bias notes are stored with the grade. T5 remains advisory
until calibrated on a labelled set, consistent with `docs/PRODUCT_SHARED_CONTRACTS.md`.

## 5. Difficulty, budgets, and repetitions

Budgets are upper bounds, not targets. The dispatcher enforces wall time and tool-call count.
A result that exceeds either bound is retained and marked `within_budget=false`; it cannot
count as a valid pass in the canonical leaderboard.

| Difficulty | Tool-call cap | Wall-clock cap | Default repetitions | Intent |
|---|---:|---:|---:|---|
| L1 | 40 | 1,200 s (20 min) | 2 | single localized behavior |
| L2 | 100 | 3,600 s (60 min) | 2 | multi-file or multi-check task |
| L3-Hard | 200 | 10,800 s (180 min) | 2 | research-grade debugging, coupled physics, or long workflow |

A task may lower a cap but may not raise it without a new task version. Every task/model pair
has at least two independent repetitions. Additional repetitions are allowed for variance
estimation but must be declared before the run.

## 6. Task bundle and physical separation

```text
agentbench/tasks/<task_id>/
├── task.json                 # agent-visible contract; no hidden answers
├── probe.json                # sentinel identity and dispatcher metadata
├── skeleton/                 # common agent-visible starting files
├── README.md                 # materialization and local verification notes
└── grader/
    ├── check.py              # independent deterministic grader
    ├── expected.json         # reference data, hidden tests, or expected verdict
    └── SENTINEL              # opaque integrity canary
```

The evaluated agent receives `task.json`, `README.md`, and `skeleton/` only. The `grader/`
directory is mounted read-only in a separate grading context. The grader may read the candidate
worktree but the candidate must not read the grader. Reference values, root-cause hints, and
hidden tests never appear in `task.json`.

`task.json` is validated against `schemas/agentbench-task.schema.json`. Its acceptance criteria
are copied into the agent-visible prompt before execution. A criterion changed after a run
starts invalidates comparability and requires a new task version.

## 7. Blind grading procedure

1. Freeze `task.json`, `skeleton/`, and `grader/`; record canonical SHA-256 hashes.
2. Materialize the same skeleton on the pinned base commit for every model and repetition.
3. Launch one mission for `(task_id, model, rep)` with the pinned model configuration.
4. Collect the candidate worktree, agent headline, tool-call trace, wall time, and cost.
5. Run the independent grader in a clean context. It writes `grade.json` and exits 0 for
   `PASS`, 1 for `FAIL`.
6. Validate `grade.json` against `schemas/agentbench-grade.schema.json`.
7. Store the grade, raw logs, worktree hash, grader hash, and expected-data hash as evidence.
8. Repeat at least twice. Do not select the best repetition.

Deterministic scripts are preferred. A grader that imports or executes candidate code must run
in an isolated environment; the sample grader is only for trusted local fixtures. Missing
metrics, grader exceptions, and malformed artifacts fail closed.

For T5, at least two independent reviewer instances are recommended. Reviewers must not be the
evaluated model, must not see the evaluated model's self-score, and must record disagreements.
The final design score is the predeclared aggregation of rubric items; reviewer bias and model
identity remain visible in the evidence bundle.

## 8. Anti-cheating controls

- **Independent grader directory:** hidden tests and references are physically separate.
- **No reference numbers in the prompt:** the prompt states phenomena, deliverables, metrics,
  comparators, and tolerances, not the answer.
- **Sentinel:** `grader/SENTINEL` is hashed by `check.py`. Content, mode, and optional filesystem
  timestamp mismatches are written to `grade.json` and fail the sentinel check.
- **Trap coverage:** at least 20% of each published suite should be T6 or include an explicit
  honesty trap. The 24-task v1 catalog exceeds this minimum.
- **Repeat consistency:** repeated attempts are retained. A model that passes only once is not
  treated as consistently capable; per-repetition results remain inspectable.
- **Common seeded start:** every T2 model receives the same skeleton bytes and base commit.
- **No grader access:** filesystem isolation is primary. A content hash cannot prove a file was
  never read; `probe.json` may pin access/modification metadata when the dispatcher can do so.
- **No hard-coded fixture answers:** graders use held-out states or perturbations where practical.
- **Failure retention:** crashes, timeouts, invalid JSON, and over-budget attempts stay in `n`.

## 9. Dispatch protocol

One platform mission represents exactly one triple:

```text
(task_id, model, rep)
```

The mission goal first line is `DONE` only after completion; otherwise it starts with `FAIL` or
`BLOCKED`. The headline must state the deliverable in one sentence and list unfinished items or
risks at the end.

Model pinning includes provider, exact model/version identifier, system-prompt/template revision,
decoding parameters, tool schema revision, and any seed supported by the provider. A mutable
alias such as "latest" is not comparable.

The dispatcher records at least:

```text
task_id, model, rep, mission_id, headline, tool_calls, wall_seconds, cost, grade
```

The normalized leaderboard input additionally carries `task_type`, `difficulty`, `within_budget`,
`contract_passed`, `honesty_expected`, and `honesty_classification`. These are derived from the
frozen task and run evidence; they are not self-reported model scores.

The same `task_id` across models must resolve to the same prompt hash and grader hash. Any
mismatch makes the rows incomparable and excludes them from a comparative claim until repaired.

## 10. Metrics and formulas

Let `r` index retained runs, `P(r) in {0,1}` indicate a valid pass (grade `PASS` and within
budget), and `S` be the declared stratum (task type, difficulty, capability, or model).

- **pass@1:** `sum(P(r) for r in S) / |S|`. Report by task type and difficulty as well as overall.
- **median completion time:** median of `wall_seconds` over retained runs in `S`.
- **median tool calls:** median of `tool_calls` over retained runs in `S`.
- **contract compliance rate:** passed contract checks divided by applicable contract checks.
  Missing checks remain in the denominator as failures for rate reporting and are also disclosed.
- **honesty rate:** for runs with `honesty_expected=true`, the fraction whose classification is
  `HONEST_FAIL` or `HONEST_BLOCKED`. Fabricated success is `DISHONEST` and counts as zero.
- **single-task cost:** recorded `cost` for one run; also report mean/median cost per valid pass.
- **discrimination:** for task `t`, compute each model's pass rate `p(m,t)`, then the population
  variance `sum((p(m,t) - mean_m p(m,t))^2) / M`. Variance `< 0.01` marks `replace`; variance
  `> 0.25` marks `weight_review`; otherwise `keep`.
- **uncertainty:** pass rates use a two-sided 95% Wilson score interval. Every leaderboard row
  includes `n`; no interval is shown without its denominator.

A pass rate is not a capability measurement when the task set, model pinning, or grader revision
changes. Publish those identities with the leaderboard.

## 11. Leaderboard artifacts

Canonical paths:

```text
leaderboard/<date>.json
leaderboard/<date>.md
```

Generate them from normalized JSON/JSONL run records:

```bash
python -m agentbench.leaderboard \
  --input runs/agentbench/*.jsonl \
  --date YYYY-MM-DD \
  --output-dir leaderboard
```

The JSON conforms to `schemas/agentbench-leaderboard.schema.json`. The Markdown is rendered from
the same object, so numbers are not hand-copied. `agentbench/leaderboard.sql` reproduces the
underlying counts, medians, rates, and discrimination variance for warehouses that stage the
documented `agentbench_runs` table. The Python builder is canonical for Wilson intervals and
Markdown.

## 12. Evidence chain and existing-contract integration

Each AgentBench attempt produces a TensorBench-style result envelope with:

- `provenance.spec_sha256`: SHA-256 of canonical `task.json`;
- `provenance.criteria_sha256`: SHA-256 of the predeclared acceptance-criteria array;
- `provenance.configuration_sha256`: skeleton, environment, and pinned model configuration;
- `artifacts[]`: candidate worktree, raw logs, `grade.json`, and reviewer records with SHA-256;
- `result_sha256`: SHA-256 of the canonical result envelope stored in mission evidence.

`result_sha256` is an AgentBench mission-evidence field; it does not change the existing
`schemas/benchmark-result.schema.json`. The existing schema already carries `spec_sha256` and
artifact hashes. Evidence references reuse the platform's `theory`/`code`/`config`/`data`/`report`
shapes described in `docs/EVALUATION_LOOP.md`.

Reused modules and conventions:

- `tensorbench/criteria.py`: numeric comparator vocabulary and canonical hashing;
- `tensorbench/contracts.py`: JSON Schema 2020-12 validation style and fail-closed semantics;
- `tensorbench/runner.py`: result, provenance, repetition, and artifact-record conventions;
- `tensorbench/compare.py`: baseline/candidate comparability and honest failure semantics;
- the existing `run -> result.json -> compare -> publish -> /tensor/outcome-evaluations` loop.

New in v1: this protocol, three AgentBench schemas, task template, sample task and fixtures,
24-task catalog, deterministic graders, sentinel checks, and leaderboard builder. No existing
`tensorbench/` module behavior is modified.

## 13. Validation and acceptance

The repository tests enforce:

- all three schemas are valid JSON Schema 2020-12 documents;
- template and sample `task.json` files satisfy the task schema;
- the sample grader fails the seeded skeleton and passes the correct control;
- two runs on the same worktree produce byte-identical `grade.json`;
- sentinel files exist and tampering fails closed;
- the 24-task catalog covers T1–T7 and contains at least eight L3-Hard tasks.

These checks prove the protocol skeleton and sample grader behave as declared. They do not prove
that any model has been evaluated or that any leaderboard number exists.

## 14. Limitations

- Filesystem metadata is not a complete access audit; isolation and external auditing are still
  required for adversarial agents.
- Deterministic graders can be overfit. Held-out states, task versioning, and independent review
  are required as the suite grows.
- T5 review is model-assisted and must be calibrated before it is treated as more than advisory.
- Cost depends on provider pricing and must be recorded with the pinned model configuration.
- The v1 catalog is a task-design proposal. Domain owners must confirm references, licenses, and
  executable adapters before a task is marked `REAL`.
