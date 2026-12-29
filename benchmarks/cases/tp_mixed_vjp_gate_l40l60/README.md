# TP-MIXED-VJP-GATE-L40L60 — mixed-precision VJP admission gate (promoted TensorPhysics case)

Promoted case for **TensorPhysics HPC agenda item AG-03** (2026-12): bring the
mixed-precision VJP admission gate (bf16/fp32 backward admitted only when the
FP64 forward is unchanged and the gradient meets tolerance) into
`benchmarks/cases` as a first-class TensorBench case, measured on the SUBOFF
hull trajectory at L ∈ {8, 40, 60} (steps {3, 10, 10}) with 5 repeats.

**Status: experimental (real result, FAIL: `bf16_grad_fd_l40`)** — the case is
registered with a real result (`result.json`); the gate correctly rejects the
bf16 backward at L=40 (1.79e-2 > 1e-2, 5/5 repeats consistent) while admitting
fp32/fp64 at every L and rejecting the negative control at every L.  The
`bf16_grad_fd_l40` criterion is an honest FAIL on the known-failing baseline
(1.80e-2), so the case stays `experimental` (real result but not all criteria
passed).

## Sources

- **Specification ticket**: W1P-AG-03S (spec merged into this repo as
  `spec.json`, status `pending` at spec time).
- **Implementation ticket**: TensorPhysics PR #813 (merge commit
  `e493dc95356a355514a0d32821a589ff84702d45`), which landed
  `src/tensorphysics/mixed_vjp.py`, `benchmarks/mixed_vjp_gate/` (workload,
  pinned, metrics, evidence) and `docs/research/REPORT_W1-AG-03.md`.
- **Registration ticket**: W1-AG-03R (this case directory).

## How the workload runs

The workload (`workload.py`) pins the TensorPhysics commit (`pinned.json`),
creates a temporary read-only worktree of TensorPhysics at that commit, and
runs the sibling `benchmarks/mixed_vjp_gate/workload.py` in its **phased** form
(per the sibling README):

- `--phase fwd` — FP64 reference forward (one fresh process per (L, repeat));
- `--phase fd`  — float64 centred finite difference (one fresh process per
  (L, repeat));
- `--phase vjp` — fp32/bf16 mixed-precision VJP plus the gate decision (one
  fresh process per (L, repeat)).

Each phase is a separate process (3 L × 5 repeats × 3 phases = 45 fresh
processes); the fwd/fd phases are independent and run in parallel, the vjp
phases run after the fwd/fd evidence is written.  The sibling `_write_metrics`
then aggregates the evidence into the flat scope-qualified metrics file
(`<metric>::<scope>`, 12 keys): **max over the 5 repeats** for the gradient
errors and the FP64 forward diff, **min** for the negative control (per the
spec metrics aggregation).  The temporary worktree is removed after the run;
the sibling checkout is treated as read-only.

## 12-criterion result table

| criterion | scope | value | threshold | verdict |
|---|---|---|---|---|
| `bf16_grad_fd_l8`  | l8  | 5.72e-4  | ≤ 1e-2 | PASS |
| `bf16_grad_fd_l40` | l40 | **1.79e-2** | ≤ 1e-2 | **FAIL** |
| `bf16_grad_fd_l60` | l60 | 7.66e-3  | ≤ 1e-2 | PASS |
| `fp32_grad_fd_l8`  | l8  | 4.42e-8  | ≤ 1e-5 | PASS |
| `fp32_grad_fd_l40` | l40 | 3.28e-7  | ≤ 1e-5 | PASS |
| `fp32_grad_fd_l60` | l60 | 3.40e-7  | ≤ 1e-5 | PASS |
| `fp64_forward_l8`  | l8  | 0.0      | = 0.0  | PASS |
| `fp64_forward_l40` | l40 | 0.0      | = 0.0  | PASS |
| `fp64_forward_l60` | l60 | 0.0      | = 0.0  | PASS |
| `negctl_rejected_l8`  | l8  | 1.0 | ≥ 1.0 | PASS |
| `negctl_rejected_l40` | l40 | 1.0 | ≥ 1.0 | PASS |
| `negctl_rejected_l60` | l60 | 1.0 | ≥ 1.0 | PASS |

Overall: **11/12 PASS, 1 FAIL** (`bf16_grad_fd_l40`), score 0.9167 — the gate
is correct (it rejects the known-failing bf16 L=40 case) and the case is
registered as `experimental` with the honest FAIL recorded.

## Baseline comparison

The spec's `acceptance.baseline` records `known_failing = bf16 l40 1.80e-2`.
The registered run measures **1.79e-2** (5/5 repeats consistent), i.e. the
same magnitude and the same FAIL verdict (> 1e-2).  The run-to-run difference
from the promoted TensorPhysics evidence (1.7866138887904892e-2) is below
1e-6 relative — see `reference_artifact.json` for the side-by-side table.

## Notes

- **CPU bf16 path**: on the CPU runner the bf16 VJP uses the CPU fallback
  `mixed_mm_bf16_cpu` (FP64 forward, bf16-operand backward via
  `a.T.bfloat16() @ g.bfloat16()`); the CUDA `out_dtype=float32` accumulation
  is not available on CPU in the installed torch release.  The FP64 forward is
  held fixed in every precision mode (hence `fp64_forward_diff == 0.0` at
  every L).
- **Not done in this registration**: GPU runs (no GPU on the runner) and
  fixing the bf16 L=40 precision (the FAIL is the point of the gate and is
  recorded honestly; a fix is out of scope for this registration ticket).

## Files

- `spec.json` — the merged specification (status `experimental`).
- `pinned.json` — the pinned TensorPhysics commit and trajectory sha256s.
- `workload.py` — the TensorBench workload (phased, parallel).
- `result.json` — the registered run result (schema-validated).
- `reference_artifact.json` — the promoted evidence vs this-run side-by-side.
