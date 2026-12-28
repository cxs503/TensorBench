# [锚点=RV-W1-TB2] docs(research): cross-model review of the wave-1 TensorBench contract PRs #48 and #51 and the red main test suite

Independent cross-model review (adversarial-review skill). The reviewer is a
separate agent from the PR authors and the coordinator; every number below was
produced by the reviewer's own commands or scripts, never copied from a report.

## 1. 范围与方法

**Scope (read-only).** PR #48 (TP-CI-ARCH-MATRIX) and PR #51
(TP-GEMM-D3Q19-STEP-AD) as merged into `main` (merge commits `c73d3b4` and
`0e00d27`), plus the files they touch: `benchmarks/cases/build_index.py`,
`benchmarks/cases/index.json`, `benchmarks/cases/tp_ci_arch_matrix/*`,
`benchmarks/cases/tp_gemm_d3q19_step_ad/*`, `schemas/benchmark-result.schema.json`,
`tensorbench/runner.py`, `tensorbench/criteria.py`, `tensorbench/cli.py`,
`tests/test_tp_ci_arch_matrix_case.py`, `tests/test_scoped_metrics.py`,
`tests/test_runner_environment.py`, `tests/test_adnum_wave1_case.py`.
Sibling repositories (TensorPhysics / TensorLBM / TensorDG / TensorFVM) were
read only, to verify the pinned commits.

**Method.**
1. Reconstructed the execution path independently: read the merged diff of each
   PR, the runner, the schemas, the tests, and the two case specs.
2. Reproduced every claim with the reviewer's own commands:
   - spec validation via `tensorbench.runner.validate_spec` / `_validate_spec`;
   - index regeneration in a clean temporary worktree at `origin/main`
     (`git worktree add`, then `build_index.py --check` and a fresh build);
   - the two failing tests via `pytest` on the clean main tree;
   - the full test suite (`pytest -q --continue-on-collection-errors tests/`
     and the CI-style `pytest -q tests/`);
   - pinned-commit existence via read-only `git cat-file` / `git merge-base
     --is-ancestor` in the sibling checkouts (the GitHub REST API was not
     reachable from this environment — see §5);
   - runner rebase integrity via `git diff 464b816..HEAD -- tensorbench/runner.py`
     and a line-level check that every non-empty line added by #50 is still
     present in the current file.
3. No reviewed file was modified. The only writes are the three review
   artifacts under `docs/research/`.

**Environment.** CPU-only runner; no accelerator was used. Python 3.11,
pytest 9.2.0, jsonschema 4.x, torch present but CUDA-unavailable.

## 2. 逐条判定表

| Claim | Verdict | One-line evidence |
|---|---|---|
| B1 PR #48 spec validates, status=pending, no result.json, index reproducible | **FIX** | Spec validates and the case is genuinely pending (top-level `status:"pending"`, no `result.json`), but the committed `index.json` is **stale** (4 cases vs 8 on a fresh build); `build_index.py --check` exits 1. The "reproducible / porcelain empty" sub-claim is false. |
| B2 the 2 failing tests on clean main | **FIX** | Both reproduced. Root cause is a **real defect**: the committed case index was generated when only 4 cases existed and was never regenerated after 4 more cases landed. Not an environment issue. Minimal fix: regenerate `index.json`. |
| B3 PR #51 pinned.json commits + spec + schema | **PASS** | All 4 pinned SHAs exist in the corresponding sibling repos' `main` history (verified read-only locally; REST API unreachable). Spec validates, `status=pending`, no `result.json`. Schema extension is backward-compatible (both existing `result.json` files, `schema_version 1.1.0`, validate with 0 errors). |
| B4 runner.py both sides' behaviour after the rebase | **PASS** | (i) `_probe_device`/`_detect_precision_mode` still called in `run_benchmark`; (ii) `spec_status`/`_validate_command(required=…)`/`_validate_criteria`/`_validate_spec` pending-reject and scoped-metric parsing all present with test coverage; (iii) no duplicate function definitions, `py_compile` OK; (iv) `git diff 464b816..HEAD` shows only expected additions — all 78478 non-empty lines added by #50 are still present, the 14 deleted lines are all pre-#50. |
| B5 main full-suite account | **FIX** | Reviewer's own run: **2 failed / 346 passed / 5 skipped** (no error). The 2 failures are the same stale-index pair; "no new failures" from #51 is confirmed. The `test_adnum_wave1_case.py` "torch device-backend import" collection error was **not reproduced** (it collects and passes here) — see §5. Minimal change to make main green: regenerate `index.json` (one file). |

## 3. 复算记录（命令 + 输出摘录）

### 3.1 B1 — spec validation and case state

```
$ python3 -c "from tensorbench.runner import validate_spec,_validate_spec; ..."
benchmarks/cases/tp_ci_arch_matrix/spec.json : validate_spec OK
benchmarks/cases/tp_ci_arch_matrix/spec.json : _validate_spec OK
benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json : validate_spec OK
benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json : _validate_spec REJECT
  ValueError: spec.benchmark.status is 'pending': ... cannot be run
```

The TP-CI-ARCH-MATRIX spec carries **both** `benchmark.status:"proposed"` and a
top-level `status:"pending"` (the test `test_spec_respects_benchmark_contract_and_workload_contracts`
asserts both). `validate_spec` reads `benchmark.status` and accepts it; the
case directory contains no `result.json` and no `ci_evidence.json`.

### 3.2 B1 — index reproducibility (the failing sub-claim)

In a clean temporary worktree at `origin/main`:

```
$ python3 benchmarks/cases/build_index.py --check ; echo RC=$?
index is stale: index.json differs from a fresh build
RC=1

$ python3 benchmarks/cases/build_index.py
wrote index.json: 8 cases, statuses {'experimental': 6, 'pending': 2}

$ git status --porcelain
 M benchmarks/cases/index.json
```

The committed `index.json` lists **4** cases (`dtmb5415`, `kvlcc2`, `suboff`,
`tp_ci_arch_matrix`); a fresh build lists **8** (the above plus `adnum_wave1`,
`stencil2d5pt`, `tp_gemm_d3q19_step_ad`, `wigley3_wave_resistance`). The
generator therefore **modifies** the tree — `git status --porcelain` is not
empty, contradicting the B1 "reproducible / byte-identical" sub-claim.

### 3.3 B2 — the two failing tests (reproduced on clean main)

```
$ python3 -m pytest -q -p no:cacheprovider tests/test_tp_ci_arch_matrix_case.py
...F.........F.....   [100%]
FAILED tests/test_tp_ci_arch_matrix_case.py::test_valid_two_arch_evidence_passes_all_criteria
  assert metrics["case_index_complete"] == 1.0  -> 0.0
FAILED tests/test_tp_ci_arch_matrix_case.py::test_committed_index_matches_fresh_build_and_covers_every_case
  assert {'case_count': 4, ...} == {'case_count': 8, ...}
2 failed, 17 passed
```

Both failures trace to `workload.py::_case_index_status`, which compares the
committed `index.json` against a fresh regeneration and reports
`complete=False` when they differ. The committed index is stale, so
`case_index_complete` is 0.0 and the equality assertion fails. This is a
**real defect** (a generated artifact that was not regenerated after new cases
landed), not a missing-git-metadata or directory-layout issue.

### 3.4 B3 — pinned commits

Read-only verification in the sibling checkouts (REST API unreachable):

```
TensorPhysics 87f491a2 2026-12-28 20:14:59 +0800  Merge #798 ...   IS ancestor of local main
TensorLBM     fb02d683 2026-12-28 19:30:15 +0800  Merge pull request #3945 ...  IS ancestor of local main
TensorDG      523d3d55 2026-12-28 18:20:01 +0800  Merge #1082 ...   IS ancestor of local main (== local HEAD)
TensorFVM     ddb2b022 2026-11-25 07:42:54 +0800  Merge #1117 ...   IS ancestor of local main
```

All four SHAs are real merge commits on their repos' `main` history, all
committed on or before the pin date (`2026-12-28`).

### 3.5 B3 — schema backward compatibility

```
$ python3 -c "from jsonschema import Draft202012Validator; ..."
benchmarks/cases/adnum_wave1/result.json            | schema_version: 1.1.0 | errors: 0
benchmarks/cases/wigley3_wave_resistance/result.json | schema_version: 1.1.0 | errors: 0
```

Only two case-level `result.json` files exist in the repository; both are
`schema_version 1.1.0` and both validate against the current
`benchmark-result.schema.json` (which adds `1.2.0` to the version enum and
optional `scope` fields) with **0 errors**. The "≥10 existing cases" sample
cannot be met because only two exist — see §5.

### 3.6 B4 — runner rebase integrity

```
$ git diff 464b816..HEAD -- tensorbench/runner.py   # 117 insertions, 14 deletions
$ python3 -c "...# every non-empty line added by #50 still present?"
#50 added lines (non-empty): 78
missing from current: 0
```

The 14 deleted lines are all from the pre-#50 `_validate_spec` body (the
command-array check and the timeout check, refactored into
`_validate_command` / `validate_spec`). None of #50's additions (docstring,
`SCHEMA_VERSION="1.2.0"`, `UNKNOWN`, `_probe_device`, `_detect_precision_mode`,
the `run_benchmark` environment fields) were removed. `py_compile` passes and
no function is defined twice in `tensorbench/runner.py`.

### 3.7 B5 — full suite on clean main

```
$ timeout 600 python3 -m pytest -q -p no:cacheprovider --continue-on-collection-errors tests/
2 failed, 346 passed, 5 skipped, 1 warning in 30.15s   (RC=1)
$ timeout 600 python3 -m pytest -q -p no:cacheprovider tests/   # CI-style, no --continue
2 failed, 346 passed, 5 skipped, 1 warning in 27.77s   (RC=1)
```

Failed: `test_tp_ci_arch_matrix_case.py::test_valid_two_arch_evidence_passes_all_criteria`,
`test_tp_ci_arch_matrix_case.py::test_committed_index_matches_fresh_build_and_covers_every_case`.
`test_adnum_wave1_case.py` collects and passes (5/5) in this environment.

## 4. 发现与最小修改建议

**Finding 1 (blocking, B1/B2/B5).** `benchmarks/cases/index.json` is stale: it
was generated when the case set had 4 members and has not been regenerated
after `adnum_wave1`, `stencil2d5pt`, `tp_gemm_d3q19_step_ad` and
`wigley3_wave_resistance` gained `spec.json`. This makes the CI red (2 failing
tests) and makes the B1 "reproducible index" claim false.

*Minimal fix (not applied by this review — the reviewed files are read-only):*
regenerate the index with the committed generator:

```diff
# run the generator; it rewrites benchmarks/cases/index.json to the 8-case form
+ python3 benchmarks/cases/build_index.py
# then commit the regenerated file
```

This single-file change makes both failing tests pass (the equality test and
the `case_index_complete` metric both depend on the committed index matching a
fresh build). No runner/schema/test change is required.

**Finding 2 (non-blocking, B1).** The B1 claim's "status=pending" wording is
ambiguous: the spec's `benchmark.status` is `"proposed"` while the top-level
`status` is `"pending"`. Both are intentional and asserted by the test, so this
is a wording nit, not a defect.

**Finding 3 (non-blocking, B3).** The "≥10 existing cases" backward-compat
sample cannot be met: only two case-level `result.json` files exist. Both pass.
The claim should be re-stated as "all existing result.json files pass".

**Finding 4 (note, B5).** The `test_adnum_wave1_case.py` "torch device-backend
import" collection error reported by the coordinator was **not reproduced** in
this environment (the file collects and passes). `torch` is not listed in the
project's `[project.optional-dependencies] test` set, so a CI image without
torch would fail this file at import time; that is a plausible but unconfirmed
explanation. See §5.

## 5. 未核项与注意点

- **GitHub REST API unreachable.** `GET https://api.github.com/repos/cxs503/<Repo>/commits/<sha>`
  was blocked by the environment's network policy, so the pinned-commit
  verification in B3 was done against the **local read-only sibling checkouts**
  (`git cat-file -t`, `git merge-base --is-ancestor`, `git show -s`). This is
  an independent verification of the same objects, but it is not the exact
  API call the claim specified; the API path remains unverified.
- **GitHub Actions log for the failing run** could not be fetched for the same
  reason; the failing test names are instead taken from the reviewer's own
  local reproduction (which matches the coordinator's description).
- **`test_adnum_wave1_case.py` collection error not reproduced.** The
  coordinator's "1 error" (torch device-backend import) did not occur in this
  environment. Whether it is CI-specific (torch absent from the test
  dependency set) or a transient state is **UNVERIFIABLE** here.
- **Coordinator's absolute test counts differ from the reviewer's.** The
  coordinator reported "clean main 327 / 2 / 5 / 1"; the reviewer's clean-main
  run is **346 / 2 / 5 / 0**. The +19 difference is not fully reconcilable
  without the coordinator's exact baseline commit and environment; the
  *relative* claim that matters — "no new failures from #51" — is confirmed
  (the only failures are the two #48-era stale-index tests).
- **Local `main` ref is stale.** The local `main` branch points at `464b816`
  (the #50 merge) while `origin/main`/`HEAD` is `0e00d27` (the #51 merge). All
  range checks in this review therefore used `464b816..HEAD` (equivalently
  `464b816..origin/main`), which is the intended "after #50, before/at #51"
  window.
- **No reviewed file was modified.** `git status --porcelain` on the review
  worktree is empty apart from the three new review artifacts.

## 6. 结论

- **B1: FIX** — the case is real and validates, but the committed case index is
  stale; the "reproducible / porcelain empty" sub-claim is false.
- **B2: FIX** — both failures reproduced; root cause is a real defect (stale
  generated index), minimal fix is a one-file regeneration.
- **B3: PASS** — all four pinned SHAs are real commits on their repos' `main`
  history; spec and schema are sound (with the API-reachability and
  sample-size caveats in §5).
- **B4: PASS** — the rebase preserved both sides' behaviour; no #50 line was
  deleted, no duplicate definition, `py_compile` clean.
- **B5: FIX** — reviewer's own account is 2 failed / 346 passed / 5 skipped;
  "no new failures" from #51 holds; the reported `test_adnum_wave1` collection
  error was not reproduced and is left UNVERIFIABLE.

**Headline:** `DONE — 1 FIX (B1/B2/B5 share one root cause: the committed case
index is stale and was never regenerated) / 1 PASS (B3) / 1 PASS (B4) / 1
UNVERIFIABLE (the adnum_wave1 collection error)`. The single most important
finding: **the red main suite is caused by a real, fixable defect — a stale
generated `index.json` — not by an environment or CI-vs-local difference.**
