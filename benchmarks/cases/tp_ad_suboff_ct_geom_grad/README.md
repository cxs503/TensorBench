# TP-AD-SUBOFF-CT-GEOM-GRAD — SUBOFF shape-parameter AD gradient gate (promoted TensorPhysics case)

Promoted case for **TensorPhysics HPC agenda item AG-02** (2026-12): the
end-to-end differentiable drag of the DARPA SUBOFF bare hull through the
LBM / FEM / FVM solver ladder, gated on the seven differentiable `SuboffConfig`
shape parameters (`r_over_l`, `sail_scale`, `fin_scale`, `l_over_d_mult`,
`nose_len_mult`, `stern_len_mult`, `sail_x_mult`). This is the registration
ticket (W1-AG-02R); the spec ticket (W1P-AG-02S) landed `spec.json` +
`README.md` (status `pending`), and the implementation ticket (TensorPhysics
PR #812, merge `091d17946596`) landed the workload, the pinned run point and
the evidence.

## Status: experimental (real result, FAIL: forward-field (c) for lbm, the six fem/fvm criteria, and the spec-text geometry gate)

The workload is **implemented and has a real result**. The drag coefficient is
differentiated through each solver's own step function via the TensorPhysics
AD entry, in FP64 and FP32, and compared against a centred finite difference
computed in FP64 at the two relative step sizes {1e-2, 1e-3}, with one fresh
process per scope and 1 repetition (no warmup):

- `spec.json` is the contract (metrics, acceptance, protocol, geometry gate);
- `pinned.json` pins the TensorPhysics commit (`091d17946596`, the PR #812
  merge) and the sibling commits copied verbatim from the implementation's
  `pinned.json` at that commit;
- `workload.py` creates a temporary read-only worktree of TensorPhysics at the
  pinned commit, runs the sibling workload (one fresh process per scope —
  `--scope lbm` / `--scope fem` / `--scope fvm`), converts the sibling
  `metrics.json` into the flat scope-qualified metrics file, and removes the
  worktree;
- `result.json` is the real TensorBench runner record of this run (10 criteria:
  2 PASS / 8 FAIL);
- `reference_artifact.json` keeps the sibling evidence values (15 metrics
  verbatim, `metrics.json` and `evidence/{lbm,fem,fvm}.json` sha256, run point,
  geometry-gate mother and tolerances, pinned commits) and the side-by-side
  consistency markers.

## What is measured

For each of the three solver scopes (`lbm` / `fem` / `fvm`), the sibling
workload (`benchmarks/suboff_ct_geom_grad/workload.py` at the pinned commit)
reports five metrics:

- `grad_rel_error_fp64_vs_centred_fd` — FP64 AD drag gradient vs the
  FP64-computed centred finite difference, max over the seven parameters and
  both step sizes (criterion `<= 0.01`);
- `grad_rel_error_fp32_vs_centred_fd_fp64` — FP32 AD gradient vs the same
  FP64 reference (review option A; criterion `<= 1e-3`);
- `grad_rel_diff_fp32_vs_fp64_same_run` — informational cross-check (NOT an
  acceptance criterion);
- `forward_field_rel_diff` — max relative difference between the AD-path
  forward field and the solver-native forward field (criterion `<= 1e-12`);
- `geometry_gate_pass` — precondition gate (Cb, L/B, volume of the voxelised
  hull against the mother geometry; criterion `>= 1`).

Protocol: 1 repetition, no warmup, one fresh process per scope, all runs on the
same pinned commits; the check runs in CI on CPU.

## Source and review

- **Spec ticket**: W1P-AG-02S — `benchmarks/cases/tp_ad_suboff_ct_geom_grad/spec.json`
  + `README.md` (status `pending` at spec time; the FP32 reference is fixed by
  review option A — compared against the FP64-computed centred finite
  difference).
- **Implementation ticket**: TensorPhysics PR #812 (merge
  `091d179465964399484197bbe78f400c62bd2d14`, 2026-12-29T01:50Z) — landed
  `benchmarks/suboff_ct_geom_grad/workload.py`, `pinned.json`, `metrics.json`,
  `evidence/` (`lbm.json`, `lbm_ad.json`, `lbm_fd_*.json`, `lbm_fwd.json`,
  `fem.json`, `fvm.json`), `docs/research/REPORT_W1-AG-02.md`,
  `docs/suboff_ct_geom_grad_note.md`, `tests/gradcheck_kit.py`,
  `tests/test_gradcheck_suboff_geom_grad.py`,
  `tests/test_suboff_ct_geom_grad_lbm_regression.py`.
- **Report**: `docs/research/REPORT_W1-AG-02.md` (implementation ticket,
  HONEST-FAIL for the full ladder: LBM green, FEM/FVM honest missing keys) and
  `docs/research/REPORT_W1-AG-02R.md` (this registration ticket).
- **Pinned commits**: see `pinned.json`. Every run of this case uses this
  single set of pinned commits.

## One-command reproduction

```bash
# from the TensorBench repo root, with TENSOR_ECOSYSTEM_ROOT pointing at the
# sibling ecosystem root (parent of the TensorPhysics / TensorLBM / TensorFEM /
# TensorFVM checkouts)
TENSOR_ECOSYSTEM_ROOT=<path-to-sibling-ecosystem> python3 -m tensorbench run \
    --spec benchmarks/cases/tp_ad_suboff_ct_geom_grad/spec.json \
    --output tensorbench-runs/tp_ad_suboff_ct_geom_grad \
    --project TensorPhysics \
    --revision 091d179465964399484197bbe78f400c62bd2d14
```

The workload locates the sibling ecosystem root (first hit wins:
`--ecosystem-root`, `$TENSOR_ECOSYSTEM_ROOT`, `$TENSOR_ECOSYSTEM_SRC`, or the
sibling directory `TensorPhysics` next to this repository), creates a temporary
read-only worktree of TensorPhysics at the pinned commit, runs

    python3 benchmarks/suboff_ct_geom_grad/workload.py --scope all

(which spawns one fresh process per scope), and removes the worktree
afterwards. The sibling checkouts are never modified. The LBM scope (~8 min at
L=60) may be run as chunked `--part` processes (`ad` / `fd` per parameter /
`fwd` / `assemble`) when a single process exceeds the per-command budget; the
chunking fact is recorded next to the metrics.

## Result (this registration run, 10 criteria)

| criterion | scope | value | threshold | verdict |
|---|---|---|---|---|
| `grad_rel_error_fp64_vs_centred_fd` | lbm | 7.297e-4 | `<= 0.01` | **PASS** |
| `grad_rel_error_fp64_vs_centred_fd` | fem | missing key | `<= 0.01` | **FAIL** |
| `grad_rel_error_fp64_vs_centred_fd` | fvm | missing key | `<= 0.01` | **FAIL** |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | lbm | 7.307e-4 | `<= 1e-3` | **PASS** |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | fem | missing key | `<= 1e-3` | **FAIL** |
| `grad_rel_error_fp32_vs_centred_fd_fp64` | fvm | missing key | `<= 1e-3` | **FAIL** |
| `forward_field_rel_diff` | lbm | 2.661e-6 | `<= 1e-12` | **FAIL** |
| `forward_field_rel_diff` | fem | missing key | `<= 1e-12` | **FAIL** |
| `forward_field_rel_diff` | fvm | missing key | `<= 1e-12` | **FAIL** |
| `geometry_gate_pass` | (single) | 0.0 (spec text) | `>= 1` | **FAIL** |

Score: 2/10 criteria passed (`criteria_pass_ratio` 0.2); the primary metric
(`grad_rel_error_fp64_vs_centred_fd`) reports its best scope, lbm 7.297e-4.

## The two scope discrepancies (both recorded, the criterion follows the spec text)

**(c) forward field — 1e-12 threshold vs 2.66e-6 measured.** The spec's
forward-field criterion is `<= 1e-12` relative. The LBM scope measures
`forward_field_rel_diff = 2.661e-6` — the fp32 and fp64 forward fields share a
bit-identical weight map, and the residual is the solver's fp32 rounding. The
implementation report writes "met (fp32/fp64 forward share a bit-identical
weight map, the residual is the solver's fp32 rounding)"; this registration
can only quote that explanation, not re-judge it — the criterion is FAIL per
the spec threshold, and the value is recorded honestly.

**Geometry gate — spec-text mother vs calibrated mother, 2% vs 5%/1%/5%.**
The spec's geometry-gate sub-checks are: Cb within 2% of the mother Cb (0.556),
L/B within 2% of the mother L/B (4.356/0.508 = 8.5748), and displaced volume
within 2% of the mother volume (the spec gives no volume number; this
registration derives it as the closed-cylinder volume `pi*(0.508/2)^2*4.356`
times the mother Cb 0.556 = 0.4909 m3, and records the formula in
`result.json`). The implementation's gate uses a calibrated mother (Cb
0.622004411368254, L/D 8.574803149606298, volume 0.6992118185852084 m3) with
5% / 1% / 5% tolerances and passes (`cb_rel` 2.53e-2, `l_over_d_rel` 5.60e-4,
`nabla_rel` 2.42e-2, `geometry_gate_pass` 1.0). Against the spec text, the same
voxelised hull gives `cb_rel` 9.04e-2 (Cb 0.6063 vs 0.556, > 2%), `l_over_d_rel`
5.60e-4 (passes), `nabla_rel` 3.90e-1 (volume 0.6823 vs 0.4909 m3, > 2%) — the
gate FAILS. The two verdicts differ; the criterion follows the spec text
(FAIL), and the implemented gate is recorded alongside as `implemented_gate` in
`result.json` / `reference_artifact.json`. Whether the spec should be revised is
a follow-up single, not this one.

## Not done

- **Spec revision** (the geometry-gate mother/tolerance and the forward-field
  threshold are frozen in this ticket) — tracked as a follow-up single.
- **FEM / FVM differentiable SUBOFF drag paths** — neither repository has a
  SUBOFF bare-hull drag step function at the pinned commit (FEM has
  structural/ice step functions and a revolved-mesh builder; FVM has a
  MAC-SIMPLE solver and a Fourier-body discrete adjoint); the two scopes are
  honest missing keys, not simplified stand-ins.
- No GPU, no remote CPU; all computation on the local CPU runner.
