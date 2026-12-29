# TP-GEMM-D3Q19-STEP-AD — shared GEMM/VJP step case (promoted TensorPhysics case)

Promoted case for **TensorPhysics HPC agenda item AG-01** (2026-12): bring the
shared differentiable GEMM/VJP module (one device-agnostic `local_matrix_product`
routed through `tensorphysics.gemm_vjp`) into `benchmarks/cases` as a
first-class TensorBench case, measured at the step level against the three
solver-native paths (TensorLBM / TensorDG / TensorFVM). This is the fourth
ticket (W1-AG-01R2): the spec ticket (W1-AG-01S) landed `spec.json` +
`pinned.json`; the first registration ticket (W1-AG-01R) registered the case at
TensorPhysics PR #807 (`e618de5229cf`) with an honest FAIL on
criterion (c) for tensorfvm; the optimization ticket (TensorPhysics PR #815,
merge `a6bb5632b371`) cut the shared VJP overhead; this ticket re-pins the case to
that merge commit and records a fresh real nine-criteria run.

## Status: experimental (real result, 9/9 PASS at TensorPhysics a6bb5632b371)

The workload is **implemented and has a real result** (this re-registration run
passes all nine criteria). The shared module is measured on a pinned read-only
TensorPhysics checkout against the three solver-native paths, with one fresh
process per scope and per repetition:

- `spec.json` is the contract (metrics, acceptance, protocol);
- `pinned.json` pins the TensorPhysics commit (`a6bb5632b371` for this
  re-registration; the first registration pinned `e618de5229cf`)
  and the three solver-native entry-point commits (TensorFVM re-pinned from the
  spec-time `ddb2b022` to its descendant `ca7a91d8` in the first registration,
  see `reference_artifact.json` and the sibling `repin_note.md`; the three
  solver commits are unchanged by this re-pin);
- `workload.py` creates a temporary read-only worktree of TensorPhysics at the
  pinned commit, runs the sibling measurement (which itself spawns one fresh
  process per scope and extracts the solver-native paths read-only via
  `git archive`), converts the sibling `metrics.json` into the flat
  scope-qualified metrics file, and removes the worktree. The `--evidence-dir`
  option added by PR #815 is passed to a private temporary directory so the
  sibling measurement never writes into the read-only worktree;
- `result.json` is the real TensorBench runner record of this run (9 criteria,
  9 PASS);
- `reference_artifact.json` keeps the two sibling re-run evidence sets
  (`benchmarks/gemm_vjp_step/evidence/opt/run1` and `run2` at the pinned commit:
  nine metrics verbatim, each `metrics.json` sha256, `run_manifest` seed /
  `fd_step` / timing / pinned commits), the side-by-side consistency markers,
  and the first registration's evidence values and (c) tensorfvm FAIL verdict
  as history.

## What is measured

For each of the three pinned solver configurations (scopes `tensorlbm` /
`tensordg` / `tensorfvm`), on the same FP64 CPU input, the sibling measurement
(`benchmarks/gemm_vjp_step/measure.py` at the pinned commit) reports three
metrics:

- `forward_rel_diff_fp64` — FP64 forward relative difference of the shared
  module vs the solver-native product (criterion `<= 1e-12`);
- `grad_rel_l2_vs_centred_fd` — relative L2 norm of the VJP gradient vs a
  centred finite-difference gradient of the native product (criterion
  `<= 1e-5`);
- `step_wallclock_ratio_module_vs_native` — step-level wall-clock ratio of the
  shared-module path vs the solver-native path (criterion `<= 1.05`; the
  primary metric).

Protocol: 9 timed repetitions + 1 warm-up, one fresh process per scope and per
repetition, all runs on the same pinned commits; the per-scope metric is the
median of the 9 timed repetitions.

## History

1. **First registration (W1-AG-01R)** at TensorPhysics `e618de5229cf`
   (PR #807 merge): real nine-criteria run, **8 PASS / 1 FAIL** — criterion (c)
   `step_wallclock_ratio_module_vs_native` for tensorfvm was 1.417 > 1.05 (the
   sibling evidence at the same commit: 1.371). Root cause: the shared
   `local_matrix_product` VJP path ran two extra batched `bmm` calls through a
   Python `autograd.Function` wrapper. The FAIL was recorded honestly.
2. **Optimization (W1-AG-01O)** in TensorPhysics PR #815 (merge `a6bb5632b371`):
   the local-matrix VJP is registered as a plain `bmm`; stage profiling shows
   the forward / backward module stages drop (75.3 -> 48.6 us forward,
   191.4 -> 149.3 us backward, stage ratio 1.355 -> 1.038). Two fresh-process
   re-runs recorded at that commit (`benchmarks/gemm_vjp_step/evidence/opt/run1`
   and `run2`) give wall-clock ratios 0.9428 / 0.9547 / 1.0256 (run1) and
   0.9766 / 0.9070 / 0.9597 (run2) for tensorlbm / tensordg / tensorfvm, all
   <= 1.05.
3. **Re-registration (W1-AG-01R2, this ticket)** at `a6bb5632b371`: re-pin, fresh
   real nine-criteria run, all nine criteria PASS (see the table below).

## Result (this re-registration run, 9 criteria)

Run `tb-88a104c3dc244fbfa12209617e89a07d`, implementation TensorPhysics `a6bb5632b371b2217c1ac1f0b5991c1b774b3ee5`
(`dirty: false`), 10 fresh-process workload invocations (1 warm-up + 9 timed),
336.7 s wall, median of 9 timed repetitions per
metric. TensorPhysics run1 / run2 are the two sibling re-run evidence sets at
the same pinned commit.

| metric | scope | this run | run1 | run2 | criterion | verdict (this run) | run1 | run2 |
|---|---|---|---|---|---|---|---|---|
| `forward_rel_diff_fp64` | tensorlbm | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `forward_rel_diff_fp64` | tensordg | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `forward_rel_diff_fp64` | tensorfvm | 0.0 | 0.0 | 0.0 | `<= 1e-12` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensorlbm | 1.409e-09 | 1.409e-09 | 1.409e-09 | `<= 1e-05` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensordg | 5.636e-10 | 5.636e-10 | 5.636e-10 | `<= 1e-05` | **PASS** | PASS | PASS |
| `grad_rel_l2_vs_centred_fd` | tensorfvm | 3.074e-10 | 3.074e-10 | 3.074e-10 | `<= 1e-05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensorlbm | 0.9507 | 0.9428 | 0.9766 | `<= 1.05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensordg | 0.8560 | 0.9547 | 0.9070 | `<= 1.05` | **PASS** | PASS | PASS |
| `step_wallclock_ratio_module_vs_native` | tensorfvm | 1.0320 | 1.0256 | 0.9597 | `<= 1.05` | **PASS** | PASS | PASS |

Score: 9/9 criteria passed (`criteria_pass_ratio` 1.0); the primary metric
(`step_wallclock_ratio_module_vs_native`) reports its worst scope, tensorfvm
1.0320 <= 1.05.

**Honest note on the margin**: this run's tensorfvm wall-clock ratio
(1.0320) sits 0.018 below the 1.05 line, inside the
expected fresh-process timing noise (the two sibling re-runs at the same commit
give 1.0256 and 0.9597; the first registration's failing run at the pre-optimization
commit gave 1.417). The verdict recorded here is PASS because the measured
median is <= 1.05; the run was not repeated or tuned to widen the margin, and a
future registration run could land on either side of the line.

## Source and review

- **Spec ticket**: W1-AG-01S — `benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json`
  + `pinned.json` (status `pending` at spec time).
- **Implementation ticket**: TensorPhysics PR #807 (merge
  `e618de5229cf81c22dfeceac7f20e6f93512a2f`) — landed `src/tensorphysics/gemm_vjp.py`,
  `benchmarks/gemm_vjp_step/measure.py` and
  `benchmarks/gemm_vjp_step/evidence/`.
- **Optimization ticket**: TensorPhysics PR #815 (merge
  `a6bb5632b371b2217c1ac1f0b5991c1b774b3ee5`) — plain `bmm` registration for the local-matrix VJP,
  `benchmarks/gemm_vjp_step/profile_stage.py`, `--evidence-dir`, and
  `benchmarks/gemm_vjp_step/evidence/opt/run1` + `run2`.
- **Reports**: `docs/research/REPORT_W1-AG-01.md` (implementation ticket,
  HONEST-FAIL on criterion (c) for tensorfvm), `docs/research/REPORT_W1-AG-01R.md`
  (first registration), `docs/research/REPORT_W1-AG-01R2.md` (this
  re-registration).
- **Pinned commits**: see `pinned.json`. Every run of this case uses this
  single set of pinned commits; the re-pin is recorded in `pinned.json`
  (`method`, `scope_note`) and here.

## One-command reproduction

```bash
# from the TensorBench repo root, with TENSOR_ECOSYSTEM_ROOT pointing at the
# sibling ecosystem root (parent of the TensorPhysics / TensorLBM / TensorDG /
# TensorFVM checkouts)
TENSOR_ECOSYSTEM_ROOT=<path-to-sibling-ecosystem> python3 -m tensorbench run \
    --spec benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json \
    --output tensorbench-runs/tp_gemm_d3q19_step_ad \
    --project TensorPhysics \
    --revision a6bb5632b371b2217c1ac1f0b5991c1b774b3ee5
```

The workload locates the sibling ecosystem root (first hit wins:
`--ecosystem-root`, `$TENSOR_ECOSYSTEM_ROOT`, `$TENSOR_ECOSYSTEM_SRC`, or the
sibling directory `TensorPhysics` next to this repository), creates a temporary
read-only worktree of TensorPhysics at the pinned commit, runs

    python3 benchmarks/gemm_vjp_step/measure.py --evidence-dir <private-tmp>

(which spawns one fresh process per scope and extracts the solver-native paths
read-only via `git archive`), and removes the worktree and the evidence
directory afterwards. The sibling checkouts are never modified. The runner
invokes the workload command 1 + 9 times (warm-up + timed repetitions), one
fresh process per invocation, which is 30 measurement processes in total on the
CPU runner.

## Not done

- **Status stays `experimental`**: a single registration run passing all nine
  criteria is not a validated verdict (`docs/BENCHMARK_SPEC.md`); no promotion
  to `validated` is made here.
- **No further VJP optimization**: the remaining gap to native (tensorfvm
  ~1.03) is not investigated further here.
- No GPU, no remote compute; all computation on the CPU runner, FP64 only.
