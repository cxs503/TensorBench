# TP-AD-SUBOFF-CT-GEOM-GRAD — SUBOFF shape-parameter AD gradient gate

Spec-time case (status `pending`) for TensorPhysics HPC agenda item **AG-02**
(2026-12), written per the independent review of that agenda (verdict **FIX**).
The workload — the TensorPhysics AD entry, the three solver workloads and the
per-solver regression tests — is delivered by the TensorPhysics implementation
ticket; **no `result.json` exists for this case until then** (no mock results).

## What is gated

If TensorPhysics exposes one AD entry able to differentiate **through each
solver's own step function**, then for the seven SUBOFF hull shape parameters
(`r_over_l`, `sail_scale`, `fin_scale`, `l_over_d_mult`, `nose_len_mult`,
`stern_len_mult`, `sail_x_mult` — the differentiable `SuboffConfig` axes,
defaults = mother geometry):

| # | Criterion | Reference | Comparator | Step sizes |
|---|-----------|-----------|------------|------------|
| a | FP64 drag gradient vs centred FD | centred FD **computed in FP64** (ref 0) | `abs_rel_diff <= 0.01` | relative 1e-2, 1e-3 |
| b | FP32 drag gradient vs centred FD | centred FD **computed in FP64** (ref 0) — review option A | `abs_rel_diff <= 1e-3` | same as (a) |
| c | Forward field unchanged | solver-native forward field (ref 0) | `abs_rel_diff <= 1e-12` | n/a |
| d | Geometry gate (precondition) | mother-geometry Cb, L/B, volume | gate `>= 1` (all three sub-checks pass) | n/a |

Each of (a)–(c) is evaluated per solver scope (`lbm`, `fem`, `fvm`) as the max
over the seven parameters (and both step sizes for (a)–(b)). The check must run
in CI on CPU.

## The FP32 reference (review fix, option A)

The agenda's original FP32 sub-criterion ("FP32 <= 1e-3") named no reference and
was not machine-decidable. This spec fixes it with **option A**: the FP32
gradient is compared against **the centred finite difference computed in
FP64**, with the comparator and step sizes stated as machine-readable fields on
the metric `grad_rel_error_fp32_vs_centred_fd_fp64` (`reference`, `comparator`,
`step_sizes`). The FP64 criterion is unchanged.

An informational cross-check that is **not** an acceptance criterion is also
declared: `grad_rel_diff_fp32_vs_fp64_same_run` — relative difference between
the FP32 AD gradient and the FP64 AD gradient of the same run.

## Geometry gate (precondition)

Evaluated **before any differentiation**: Cb, L/B and volume of the voxelised
hull must pass against the mother geometry (Cb 0.556, L/B = 4.356/0.508 =
8.5748, volume; 2% relative sub-check tolerances declared in the spec). A gate
failure invalidates the run — the gradient criteria are not evaluated and the
case is an honest FAIL.

## Falsification

Falsified if any solver lacks a differentiable path, any of the seven
parameters exceeds a bound, the comparison needs a loosened tolerance, or a
regression test only executes code without asserting the gradient. Every solver
in the ladder (LBM, FEM, FVM) must ship at least one regression test that fails
when the gradient is wrong (part of the implementation ticket's deliverable).

## References

- TensorPhysics `docs/research/hpc_agenda_2026-12.json`, item AG-02 (hypothesis,
  baseline, acceptance, falsification).
- Independent review of that agenda, item AG-02 (verdict FIX; `suggested_fix`
  = define the FP32 reference explicitly, option A adopted here).
- TensorLBM `docs/suboff_ad_fp32_gradient.md` section 1: FP64 AD agrees with
  the FP32 centred difference to 0.005%–0.3%; FP32 AD deviation 0.4%–18%
  (baseline the gate must beat).
- TensorPhysics `docs/infra751.md`: gradient relative L2 vs centred directional
  FD 1e-5 (the AG-01 precedent for the centred-FD reference style).

## Files

- `spec.json` — the case specification (validated by `tensorbench.runner.validate_spec`).
- No `result.json` — workload pending the TensorPhysics implementation ticket.
