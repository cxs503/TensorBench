# REPORT W1-AG-02R — SUBOFF shape-parameter gradient gate: TensorBench registration

Registration ticket for **TensorBench case TP-AD-SUBOFF-CT-GEOM-GRAD**
(anchor W1-AG-02R): promote the TensorPhysics implementation of the SUBOFF
shape-parameter AD drag gradient gate (agenda AG-02) from `pending` to
`experimental` with a pinned per-scope workload and a real result, recording
the forward-field, geometry-gate and missing-scope FAILs honestly.

## 1. Objective and scope

The case gates the end-to-end differentiable drag of the DARPA SUBOFF bare
hull through the LBM / FEM / FVM solver ladder on the seven differentiable
`SuboffConfig` shape parameters (`r_over_l`, `sail_scale`, `fin_scale`,
`l_over_d_mult`, `nose_len_mult`, `stern_len_mult`, `sail_x_mult`). The spec
(W1P-AG-02S) declares 5 metrics x 3 scopes and 10 acceptance criteria; the
implementation (TensorPhysics PR #812, merge `091d17946596`) delivered the
workload, the pinned run point and the evidence. This registration ticket:

- pins the implementation's landing commit (`091d17946596`) and the sibling
  commits copied verbatim from the implementation's `pinned.json`;
- runs the pinned workload (one fresh process per scope, 1 repetition, no
  warmup) and records the real per-scope metrics;
- judges the 10 criteria against the spec thresholds (the criterion follows
  the spec text where the implementation and the spec disagree);
- regenerates the case index and adds a contract test.

## 2. Method

The workload (`benchmarks/cases/tp_ad_suboff_ct_geom_grad/workload.py`)
creates a temporary read-only worktree of TensorPhysics at the pinned commit
(`091d17946596`) and runs the sibling workload
(`benchmarks/suboff_ct_geom_grad/workload.py`) with one fresh process per
scope. The LBM scope (~8 min at L=60, gemm solver, SDF<0 hard voxelised hull,
float64) was run as 10 chunked `--part` processes (`ad` / `f`d` per parameter /
`fwd` / `assemble`) because a single process exceeds the per-command budget;
the chunking fact is recorded next to the metrics. The FEM/FVM scopes were run
as fresh `--scope` processes and returned `delivered=false` with the missing
reason (no differentiable SUBOFF drag step function at the pinned commit). The
temporary worktree was removed after the run; no sibling file was modified.

## 3. Results

`benchmarks/cases/tp_ad_suboff_ct_geom_grad/metrics.json` (15 flat keys
`<metric>::<scope>`), this registration run vs the TensorPhysics evidence at
`091d17946596` (bit-identical for every measured value):

| metric | scope | this run | evidence | verdict (this run) |
|---|---|---|---|---|
| `grad_rel_error_fp64_vs_centred_fd` | lbm | 7.297e-4 | 7.297e-4 | **PASS** (`<= 0.01`) |
| `grad_rel_error_fp64_vs_centred_fd` | fem | missing key | missing key | **FAIL** |
| `grad_rel_error_fp64_vs_centred_fd` | fvm | missing key | missing key | **FAIL** |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | lbm | 7.307e-4 | 7.307e-4 | **PASS** (`<= 1e-3`) |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | fem | missing key | missing key | **FAIL** |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | fvm | missing key | missing key | **FAIL** |
| `grad_rel_diff_fp32_vs_fp64_same_run` | lbm | 9.839e-7 | 9.839e-7 | (informational) |
| `forward_field_rel_diff` | lbm | 2.661e-6 | 2.661e-6 | **FAIL** (`<= 1e-12`) |
| `forward_field_rel_diff` | fem | missing key | missing key | **FAIL** |
| `forward_field_rel_diff` | fvm | missing key | missing key | **FAIL** |
| `geometry_gate_pass` | lbm | 1.0 (impl.) / 0.0 (spec) | 1.0 (impl.) | **FAIL** (spec text) |
| `geometry_gate_pass` | fem | 0.0 | 0.0 | **FAIL** |
| `geometry_gate_pass` | fvm | 0.0 | 0.0 | **FAIL** |

`result.json`: 10 criteria, 2 PASS / 8 FAIL (`criteria_pass_ratio` 0.2),
schema-validated against `schemas/benchmark-result.schema.json`.
`reference_artifact.json`: 15 evidence metrics verbatim, `metrics.json` and
`evidence/{lbm,fem,fvm}.json` sha256, run point, geometry-gate mother and
tolerances, pinned commits; the side-by-side table marks every LBM metric
bit-identical and the FEM/FVM missing keys consistent.

## 4. Comparison with the agenda hypothesis

| agenda criterion | LBM scope | FEM / FVM |
|---|---|---|
| FP64 drag gradient <= 1% vs centred FD (both steps) | **met** (worst 7.3e-4) | not applicable (no step function) |
| FP32 gradient <= 1e-3 vs FP64-centred FD | **met** (worst 7.3e-4) | not applicable |
| forward field unchanged (<= 1e-12 relative) | **not met** (2.66e-6; the fp32/fp64 forward share a bit-identical weight map, the residual is the solver's fp32 rounding) | not applicable |
| every solver has a regression test that fails on a wrong gradient | **met** (LBM regression) | **not met** (no differentiable path to test) |
| geometry gate (Cb, L/B, volume) before differentiation | **not met** per the spec text (Cb 9.04% and volume 38.99% exceed the 2% sub-checks); **met** per the implementation's calibrated gate (5%/1%/5%) | not applicable |

The full-ladder hypothesis is **falsified** (FEM and FVM lack a differentiable
SUBOFF drag path; the forward-field and geometry-gate criteria fail per the
spec text) and **confirmed for the LBM gradient** (FP64 agreement 7.3e-4,
FP32 agreement 7.3e-4).

## 5. Notes / not done

- **Two scope discrepancies, both recorded, the criterion follows the spec
  text.** (c) The forward-field threshold is `1e-12`; the LBM scope measures
  `2.661e-6` (bit-identical weight map, solver fp32 rounding) — the
  implementation report writes "met", this registration can only quote that
  explanation and records the criterion as FAIL. The geometry gate: the spec
  text uses the mother Cb 0.556 / L/D 8.5748 / volume (derived here as the
  closed-cylinder volume `pi*(0.508/2)^2*4.356` x Cb 0.556 = 0.4909 m3) with
  2% sub-checks; the implementation uses a calibrated mother (Cb 0.622, L/D
  8.5748, volume 0.6992 m3) with 5%/1%/5% tolerances. The same voxelised hull
  fails the spec text (cb_rel 9.04e-2, nabla_rel 3.90e-1) and passes the
  implementation gate (cb_rel 2.53e-2, nabla_rel 2.42e-2); the criterion
  follows the spec text (FAIL), the implemented gate is recorded alongside.
- **FEM / FVM are honest missing keys**, not simplified stand-ins: neither
  repository has a SUBOFF bare-hull drag step function at the pinned commit.
- **Not done:** spec revision (the geometry-gate and forward-field thresholds
  are frozen), FEM/FVM differentiable paths — both are follow-up singles, not
  this ticket. No GPU, no remote CPU; all computation on the local CPU runner.
- **Cleanup:** the temporary TensorPhysics worktree was removed after the run;
  the sibling checkouts were never modified.

## 6. Conclusion

The registration is **complete**: the workload is pinned and really run (one
fresh process per scope; the LBM scope reproduced the TensorPhysics evidence
bit-identically, the FEM/FVM scopes returned the honest missing keys), the 10
criteria are judged 2 PASS / 8 FAIL with the forward-field, geometry-gate and
missing-scope FAILs recorded honestly, the case index is fresh (10
experimental / 2 pending on current main), and the contract test passes
without adding failures to the suite. The case is `experimental` (real result,
criteria not all passed).
