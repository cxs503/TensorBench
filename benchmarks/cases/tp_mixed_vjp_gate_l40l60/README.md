# TP-MIXED-VJP-GATE-L40L60 — mixed-precision VJP admission-gate case (spec-time)

Spec-time case for **TensorPhysics HPC agenda item AG-03** (2026-12): the
mixed-precision VJP (bf16/fp32 backward) is admitted only when the FP64
forward is unchanged and the gradient meets the per-precision tolerance
against a centred finite difference.

## Status: pending

The workload is **not implemented yet**. The gate test and the
mixed-precision VJP runs are delivered by the TensorPhysics implementation
ticket (agenda AG-03 wave-1 split: spec first in TensorBench, gate test
later in TensorPhysics). Until then:

- `spec.json` is the contract (metrics, acceptance, baseline, falsification,
  protocol);
- **no `result.json` exists and none may be fabricated** — the case stays
  `pending` in `spec.json` and the runner refuses to execute it.

## What the case measures (per L scope)

| Metric | Reference | Tolerance | Comparator |
|---|---|---|---|
| `grad_rel_error_bf16_vs_centred_fd` | 0 (centred FD of the same trajectory) | 1e-2 | `<=` |
| `grad_rel_error_fp32_vs_centred_fd` | 0 (centred FD of the same trajectory) | 1e-5 | `<=` |
| `fp64_forward_diff` | 0 (bit-identical FP64 forward) | 0.0 (`<=` on a non-negative metric, i.e. `== 0`) | `<=` |
| `negative_control_rejected` | 1 (gate rejects the corrupted backward) | 1.0 | `>=` |

Each metric is declared with `scopes: [l8, l40, l60]`, so the result carries
one measurement per trajectory length (flat key `<metric>::<scope>` in the
metrics file; `name` + `scope` fields in the result record). Acceptance is
machine-decidable: all twelve criteria (4 metrics x 3 scopes) must pass.

## Parameter grid (per the agenda acceptance text)

- L in {8, 40, 60} (scopes `l8`, `l40`, `l60`);
- 5 repeats per L, all five are acceptance samples (no warm-up exclusion);
- step counts pinned to the baseline runs: L=8 smoke 3 steps, L=40 and L=60
  10 steps;
- precisions: float64 (reference), float32, bfloat16;
- the same SUBOFF trajectory across all precision modes and all L.

## Known-failing baseline (expected first run is red)

`grad_rel_error_bf16_vs_centred_fd` at `l40` is **1.80e-2** (L=40, 10 steps,
5 repeats) against the 1e-2 gate — recorded as FAIL in the reference report.
The full baseline table (all three L, both gradient metrics, forward diff)
lives in `spec.json` under `acceptance.baseline`. The implementation ticket
turns the case green (bf16 repaired below 1e-2) or the gate permanently
rejects bf16 from the production path.

## Falsification (per the agenda)

Falsified if (a) bf16 is within the 1e-2 tolerance at any L in {8, 40, 60}
(then the "exposed at L=40" narrative does not hold), or (b) the gate fails
to reject the deliberately corrupted backward (negative control) at any L
(the gate is empty). Also falsified if the BF16 error is trajectory-dependent
in a way the gate cannot decide, or if reaching 1e-2 requires a loosened
threshold.

## Reference sources (read-only, verified at spec time)

- `TensorPhysics/examples/a100_full_compute/REPORT-phase2.md` — section 3.3
  and section 6: L=40/10 steps bfloat16 1.80e-2 FAIL vs 1e-2 gate; L=60/10
  steps 7.47e-3 PASS; smoke 9.78e-4 PASS; forward difference vs FP64
  0.0e+00 at all precisions.
- `TensorPhysics/docs/research/hpc_agenda_2026-12.json` — item AG-03
  (hypothesis, anchor, baseline, acceptance, falsification).
- `TensorPhysics/src/tensorphysics/mixed_vjp.py` and
  `TensorPhysics/tests/test_mixed_vjp.py` — the existing mixed-precision VJP
  module and gate-style test (the natural home for the implementation
  ticket's increment).

## Spec-time pin

`spec.json` records the spec-time pin of the sibling `main` commit
(`configuration.spec_time_pin`, pinned 2026-12-28). The implementation
ticket may re-pin when the gate test lands, but every run of this case must
use one single set of pinned commits, and any re-pin has to be recorded next
to the case specification.
