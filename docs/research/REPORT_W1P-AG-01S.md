# REPORT W1P-AG-01S — shared GEMM/VJP step case spec TP-GEMM-D3Q19-STEP-AD (spec-time)

Anchor: W1P-AG-01S (TensorPhysics HPC agenda 2026-12, item AG-01, split half 1:
the TensorBench spec ticket). Deliverable of this ticket: **specification +
spec-time pin + contract validation only** — no performance conclusion is
claimed, because the workload is not implemented yet (case status
`pending`, delivered by the TensorPhysics implementation ticket).

## ① Case introduction

**Physical/numerical background.** TensorLBM, TensorDG and TensorFVM each
carry their own small-k GEMM / axis-contraction / local-matrix product and
VJP code path. Agenda item AG-01 hypothesizes that routing all three
products and their VJPs through one device-agnostic module in TensorPhysics
keeps accuracy at the solver-native level and does not regress the step
wall clock. This case is the machine-decidable contract for that hypothesis.

**Case identity.**

| Field | Value |
|---|---|
| benchmark_id | `tensorbench.gemm.tp_gemm_d3q19_step_ad` |
| case_id | `TP-GEMM-D3Q19-STEP-AD` |
| spec version | 1.0.0 |
| status | `pending` (workload pending the implementation ticket) |
| precision | fp64 |
| solver scopes | `tensorlbm`, `tensordg`, `tensorfvm` |

**Parameter table (protocol, injected from spec.json).**

| Parameter | Value |
|---|---|
| timed samples per stage | 9 (median reported) |
| warm-up repetitions (excluded from timed samples) | 1 |
| process policy | one fresh process per case; every runner repetition itself a fresh process |
| commit policy | the same pinned commits across runs (pinned.json) |
| per-run timeout | 1800 s |

## ② How it was done

1. Read the in-repo benchmark contract (docs, BENCHMARK_SPEC.md) and one
   existing case spec to fix the structure; read the agenda item AG-01 and
   its independent review (verdict PASS, ledger NOVEL, sibling overlap
   PARTIAL) read-only from the sibling repository.
2. Pinned the four sibling `main` commits at spec time (read-only
   `rev-parse origin/main` on each sibling checkout, cross-checked against
   the GitHub API at pin time) into the case directory file pinned.json;
   verified the reference numbers quoted by the agenda anchor in the
   sibling documents (read-only): step-level 0.82x-0.98x of the default
   (TensorLBM small-k GEMM document, SUBOFF bare hull, split form, 148
   threads) and the 1e-12 / 1e-5 accuracy anchors (TensorPhysics infra
   document).
3. Wrote the case spec (spec.json): three metrics, each declared with the
   three solver scopes, nine acceptance criteria (3 metrics x 3 solvers),
   the agenda acceptance text and falsification conditions, status
   `pending`.
4. Minimal backward-compatible schema extension so the result record can
   express "three solvers x three metrics": a metric may declare
   `scopes`; the workload emits flat `<metric>::<scope>` keys; the result
   carries `name` plus `scope` (result schema, criteria module, runner,
   new `validate-spec` CLI command). A `pending` spec validates but is
   refused by `run`, so a pending case can never carry a fabricated
   result.
5. Validated the spec through the in-repo validation path and ran the full
   test suite (14 new tests for the extension).

## ③ Results

**Metric definition table (injected from spec.json).**

| Metric | Unit | Aggregation | Reference | Criterion | Scopes |
|---|---|---|---|---|---|
| `forward_rel_diff_fp64` | dimensionless | median | 0 | <= 1e-12 | tensorlbm, tensordg, tensorfvm |
| `grad_rel_l2_vs_centred_fd` | dimensionless | median | 0 | <= 1e-05 | tensorlbm, tensordg, tensorfvm |
| `step_wallclock_ratio_module_vs_native` | dimensionless | median | 1.0 | <= 1.05 | tensorlbm, tensordg, tensorfvm |

**Pinned commits (spec-time pin; first 8 chars shown, full shas in
pinned.json, pinned at 2026-12-28T12:40:42Z).**

| Repository | Commit (first 8) | Ref |
|---|---|---|
| TensorPhysics | `87f491a2` | main |
| TensorLBM | `fb02d683` | main |
| TensorDG | `523d3d55` | main |
| TensorFVM | `ddb2b022` | main |

This is a **spec-time pin**: the four sibling `main` commits at the date the
spec was written. The implementation ticket may re-pin when the shared
module lands, but every run of this case must use one single set of pinned
commits, and any re-pin has to be recorded next to the case specification.

**Contract validation output (in-repo `validate-spec` command, sanitized
path field).**

```json
{
  "valid": true,
  "spec": "tp_gemm_d3q19_step_ad spec.json (case directory)",
  "benchmark_id": "tensorbench.gemm.tp_gemm_d3q19_step_ad",
  "status": "pending",
  "metrics_declared": 3,
  "criteria_declared": 9,
  "errors": []
}
```

**Test suite tail (full run, in-repo pytest).**

```
306 passed, 5 skipped, 1 warning in 13.16s
```

## ④ Result figures

No figures: this is a pure specification/contract ticket (no workload, no
measured field quantities, no comparison curves). The case is `pending`;
field plots and baseline-comparison curves will be produced by the
implementation ticket once the workload exists.

## ⑤ Caveats

- **No performance conclusion.** The case is `pending`: no workload, no
  result.json, and the runner refuses to execute it. Any future result must
  come from the implementation ticket running the pinned configuration.
- **Spec-time pin semantics.** Sibling `main` moved after the pin date for
  some repositories; that is expected and is exactly why the pin exists.
  Re-pinning is allowed by the implementation ticket but must be recorded.
- **Scope extension is minimal and backward compatible.** Metrics without
  `scopes` keep the bare name everywhere; existing cases and results are
  unchanged (full suite green, see ③).
- **Warm-up declaration.** The spec declares one warm-up repetition
  excluded from the nine timed samples; the agenda fixes the nine timed
  samples and the median but not the warm-up count, so this is a
  spec-level protocol decision recorded here for the implementation
  ticket.
- **Reference numbers** (0.82x-0.98x step-level; 1e-12 / 1e-5 accuracy
  anchors) were verified read-only in the sibling documents at spec time;
  they are cited as the agenda anchor source, not re-measured here.

## ⑥ Error judgement

No measured quantity exists to compare against a baseline: the workload is
not implemented (case status `pending`), so **no error percentage can be
computed in this ticket, and none is claimed** — the reason is the missing
workload, not a measurement shortfall. The verifiable claims of this
ticket are contract-level and all hold:

| Check | Baseline | Result |
|---|---|---|
| spec validates against the in-repo spec contract | `validate-spec` exit 0, `valid: true` | pass |
| pending spec refused by `run` (no fabricated result possible) | runner error on the pending spec | pass |
| schema extension backward compatible | full in-repo test suite | 306 passed, 5 skipped, 1 warning in 13.16s |
| pinned shas exist in the sibling checkouts and match the spec-time `origin/main` state | `git cat-file` + reflog on each sibling checkout | pass (4/4) |
| agenda reference numbers present in the cited sibling documents | read-only grep of the two cited documents | pass (0.82x-0.98x; 1e-12; 1e-5) |

Explicit answer to "is the error < 3%": **not applicable** — there is no
measured key quantity in this ticket (pending case); the three acceptance
thresholds (1e-12, 1e-5, 1.05) are predeclared contract values taken from
the agenda, not measured errors.
