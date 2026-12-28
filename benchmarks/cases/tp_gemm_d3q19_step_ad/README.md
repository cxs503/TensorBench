# TP-GEMM-D3Q19-STEP-AD — shared GEMM/VJP step case (spec-time)

Spec-time case for **TensorPhysics HPC agenda item AG-01** (2026-12): one
device-agnostic GEMM/VJP module in TensorPhysics shared by TensorLBM, TensorDG
and TensorFVM.

## Status: pending

The workload is **not implemented yet**. The shared module and the three
solver workloads are delivered by the TensorPhysics implementation ticket
(the AG-01 module half, opened after this spec lands). Until then:

- `spec.json` is the contract (metrics, acceptance, falsification, protocol);
- `pinned.json` records the spec-time pin of the four sibling `main` commits;
- **no `result.json` exists and none may be fabricated** — the case stays
  `pending` in `spec.json` and the runner refuses to execute it.

## What the case measures (per pinned solver configuration)

| Metric | Reference | Tolerance | Comparator |
|---|---|---|---|
| `forward_rel_diff_fp64` | 0 (solver-native product) | 1e-12 | `<=` |
| `grad_rel_l2_vs_centred_fd` | 0 (centred directional finite difference) | 1e-5 | `<=` |
| `step_wallclock_ratio_module_vs_native` | 1.0 (native step wall clock) | 0.05 (ratio `<=` 1.05) | `<=` |

Each metric is declared with `scopes: [tensorlbm, tensordg, tensorfvm]`, so the
result carries one measurement per solver (flat key `<metric>::<scope>` in the
metrics file; `name` + `scope` fields in the result record). Acceptance is
machine-decidable: all nine criteria (3 metrics x 3 solvers) must pass.

## Protocol (per the agenda acceptance text)

- nine timed samples per stage, **median** reported;
- **one fresh process per case** (each solver configuration in its own fresh
  process; every runner repetition is itself a fresh process);
- the **same pinned commits across runs** (see `pinned.json`).

## Falsification (per the agenda)

Falsified if any solver exceeds a tolerance, the change needs a different
physical operator or boundary condition, or a fourth code path is introduced.
A shared entry that regresses the step clock is an honest FAIL, not a
refactor.

## Reference sources (read-only, verified at spec time)

- `TensorLBM/docs/small_k_gemm.md` — Result: step-level 0.82x-0.98x of the
  default (SUBOFF bare hull, split form, 148 threads); kernel-vs-framework
  0.67x-1.82x over the shape table.
- `TensorPhysics/docs/infra751.md` — Interpretation: FP64 forward
  absolute/relative 1e-12; gradient relative L2 and centred directional
  finite difference 1e-5.

## Pinned commits

`pinned.json` is a **spec-time pin**: the four sibling `main` commits at the
date the spec was written, taken read-only (`git -C <sibling checkout>
rev-parse origin/main`, cross-checked against the GitHub API). The
implementation ticket may re-pin when the shared module lands, but every run
of this case must use one single set of pinned commits, and any re-pin has to
be recorded next to the case specification.

## Files

- `spec.json` — benchmark specification (status `pending`);
- `pinned.json` — spec-time pin of the four sibling commits;
- `README.md` — this file.
