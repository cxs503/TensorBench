# TP-GEMM-D3Q19-STEP-AD — shared GEMM/VJP step case (promoted TensorPhysics case)

Promoted case for **TensorPhysics HPC agenda item AG-01** (2026-12): bring the
shared differentiable GEMM/VJP module (one device-agnostic `local_matrix_product`
routed through `tensorphysics.gemm_vjp`) into `benchmarks/cases` as a
first-class TensorBench case, measured at the step level against the three
solver-native paths (TensorLBM / TensorDG / TensorFVM). This is the third
ticket (W1-AG-01R); the spec ticket (W1-AG-01S) landed `spec.json` +
`pinned.json`, and the implementation ticket (TensorPhysics PR #807) landed the
module, the measurement and the evidence.

## Status: experimental (real result, FAIL: criterion (c) for tensorfvm)

The workload is **implemented and has a real result**. The shared module is
measured on a pinned read-only TensorPhysics checkout against the three
solver-native paths, with one fresh process per scope and per repetition:

- `spec.json` is the contract (metrics, acceptance, protocol);
- `pinned.json` pins the TensorPhysics commit and the three solver-native
  entry-point commits (TensorFVM re-pinned from the spec-time `ddb2b022` to its
  descendant `ca7a91d8`, see `reference_artifact.json` / the sibling
  `repin_note.md`);
- `workload.py` creates a temporary read-only worktree of TensorPhysics at the
  pinned commit, runs the sibling measurement (which itself spawns one fresh
  process per scope and extracts the solver-native paths read-only via
  `git archive`), converts the sibling `metrics.json` into the flat
  scope-qualified metrics file, and removes the worktree;
- `result.json` is the real TensorBench runner record of this run (9 criteria:
  8 PASS / 1 FAIL);
- `reference_artifact.json` keeps the sibling evidence values (nine metrics
  verbatim, `metrics.json` sha256, `run_manifest` seed / `fd_step` / timing,
  re-pin note) and the side-by-side consistency markers.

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

## Source and review

- **Spec ticket**: W1-AG-01S — `benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json`
  + `pinned.json` (status `pending` at spec time).
- **Implementation ticket**: TensorPhysics PR #807 (merge
  `e618de5229cf81c22dfeceac7f20e6f93512a2f`, 2026-12-28T19:54Z) — landed
  `src/tensorphysics/gemm_vjp.py`, `benchmarks/gemm_vjp_step/measure.py` and
  `benchmarks/gemm_vjp_step/evidence/` (`metrics.json`, `run_manifest.json`,
  `pinned_repin.json`, `repin_note.md`, `repro_run.json`).
- **Report**: `docs/research/REPORT_W1-AG-01.md` (implementation ticket,
  HONEST-FAIL on criterion (c) for tensorfvm) and
  `docs/research/REPORT_W1-AG-01R.md` (this registration ticket).
- **Pinned commits**: see `pinned.json`. Every run of this case uses this
  single set of pinned commits.

## One-command reproduction

```bash
# from the TensorBench repo root, with TENSOR_ECOSYSTEM_ROOT pointing at the
# sibling ecosystem root (parent of the TensorPhysics / TensorLBM / TensorDG /
# TensorFVM checkouts)
TENSOR_ECOSYSTEM_ROOT=<path-to-sibling-ecosystem> python3 -m tensorbench run \
    --spec benchmarks/cases/tp_gemm_d3q19_step_ad/spec.json \
    --output tensorbench-runs/tp_gemm_d3q19_step_ad \
    --project TensorPhysics \
    --revision e618de5229cf81c22dfeceac7f20e6f93512a2f
```

The workload locates the sibling ecosystem root (first hit wins:
`--ecosystem-root`, `$TENSOR_ECOSYSTEM_ROOT`, `$TENSOR_ECOSYSTEM_SRC`, or the
sibling directory `TensorPhysics` next to this repository), creates a temporary
read-only worktree of TensorPhysics at the pinned commit, runs

    python3 benchmarks/gemm_vjp_step/measure.py

(which spawns one fresh process per scope and extracts the solver-native paths
read-only via `git archive`), and removes the worktree afterwards. The sibling
checkouts are never modified.

## Result (this registration run, 9 criteria)

| metric | scope | value | criterion | verdict |
|---|---|---|---|---|
| `forward_rel_diff_fp64` | tensorlbm | 0.0 | `<= 1e-12` | **PASS** |
| `forward_rel_diff_fp64` | tensordg | 0.0 | `<= 1e-12` | **PASS** |
| `forward_rel_diff_fp64` | tensorfvm | 0.0 | `<= 1e-12` | **PASS** |
| `grad_rel_l2_vs_centred_fd` | tensorlbm | 1.409e-09 | `<= 1e-5` | **PASS** |
| `grad_rel_l2_vs_centred_fd` | tensordg | 5.636e-10 | `<= 1e-5` | **PASS** |
| `grad_rel_l2_vs_centred_fd` | tensorfvm | 3.074e-10 | `<= 1e-5` | **PASS** |
| `step_wallclock_ratio_module_vs_native` | tensorlbm | 0.970 | `<= 1.05` | **PASS** |
| `step_wallclock_ratio_module_vs_native` | tensordg | 0.887 | `<= 1.05` | **PASS** |
| `step_wallclock_ratio_module_vs_native` | tensorfvm | 1.417 | `<= 1.05` | **FAIL** |

Score: 8/9 criteria passed (`criteria_pass_ratio` 0.889); the primary metric
(`step_wallclock_ratio_module_vs_native`) reports its worst scope, tensorfvm
1.417 > 1.05.

## Why tensorfvm's wall-clock ratio is > 1.05

The shared `local_matrix_product` (in `tensorphysics.gemm_vjp`) is
device-agnostic and routes all three solvers through one module. For the
tensorfvm scope the shared-module VJP path performs **two extra batched
`bmm`**s compared with the solver-native path (see
`docs/research/REPORT_W1-AG-01.md`), so the step-level wall-clock ratio of the
module path vs the native path is ~1.37–1.42 on the CPU runner — above the
1.05 criterion. The forward and gradient metrics are bit-identical to the
sibling evidence (0.0 / 1.409e-09 / 5.636e-10 / 3.074e-10), so the FAIL is
isolated to the performance criterion (c) for tensorfvm and is recorded
honestly.

## Not done

- **Fused VJP optimisation** for the tensorfvm scope (removing the two extra
  `bmm`s) is **not** part of this ticket — it is tracked separately as
  AG-01-OPT.
- No GPU, no remote CPU; all computation on the local CPU runner, FP64 only.
