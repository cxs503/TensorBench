# REPORT W1P-AG-03S — mixed-precision VJP admission-gate case spec TP-MIXED-VJP-GATE-L40L60 (spec-time)

Anchor: W1P-AG-03S (TensorPhysics HPC agenda 2026-12, item AG-03, wave-1
split: spec first in TensorBench, gate test later in TensorPhysics).
Deliverable of this ticket: the case specification only (spec.json plus
README.md in the case directory tp_mixed_vjp_gate_l40l60). No gate
implementation, no workload, no result.json.

## ① Case introduction

**Physical background.** The mixed-precision VJP (bfloat16/float32 backward
with an unchanged FP64 forward) is the precision knob that lets a training
path run on a 40 GB data-center GPU class without silently poisoning the
gradient. Agenda item AG-03 (2026-12) hypothesises that this knob becomes a
machine-decidable admission gate when it is expressed as two conditions:
(i) the FP64 forward is unchanged, and (ii) the gradient relative error
against a centred finite difference is within the per-precision tolerance.
The recorded BF16 failure at L=40 (1.80e-2, reference report section 3.3)
sits above the 1e-2 gate, so the gate must expose it at L=40 rather than
letting it surface further downstream.

**Geometry / trajectory.** SUBOFF hull trajectory, the same trajectory
across all precision modes and all L (trajectory files of the sibling
phase-2 runs: suboff-smoke.json for L=8, suboff09.json for L=40,
suboff09-l60.json for L=60).

**Parameter table (protocol, injected from spec.json).**

| Item | Value |
|---|---|
| L grid | 8, 40, 60 (scopes l8, l40, l60) |
| repeats per L | 5 (all five are acceptance samples, no warm-up exclusion) |
| steps per L | l8: 3 (smoke), l40: 10, l60: 10 (pinned to the baseline runs) |
| precisions | float64 (reference), float32, bfloat16 |
| negative control | deliberately corrupted backward, must be rejected at every L |
| case status | pending (workload delivered by the TensorPhysics implementation ticket) |

## ② How it was done

1. Read the in-repo benchmark contract (docs, BENCHMARK_SPEC.md) and the
   spec-contract validation in the runner (validate_spec, criteria
   comparators and aggregations, pending-status semantics).
2. Read-only cross-check of the sibling documents: the HPC agenda JSON
   (hpc_agenda_2026-12.json, item AG-03: hypothesis, anchor, baseline,
   acceptance, falsification), the review JSON (review_hpc_agenda_2026-12.json,
   verdict PASS, ledger NOVEL, sibling_overlap PARTIAL, wave1 action split),
   and the phase-2 report (REPORT-phase2.md, sections 3.3 and 6) to verify
   the 1.80e-2 context verbatim: L=40, 10 steps, 5 repeats, bfloat16,
   FAIL against the 1e-2 gate.
3. Wrote the case spec (spec.json): four metrics, each declared with the
   three L scopes, twelve acceptance criteria, the known-failing baseline
   section, the falsification clause, and the spec-time pin of the sibling
   main commit (a3ce2ecd8823, pinned 2026-12-28, recorded in
   configuration.spec_time_pin).
4. Validated the spec with the in-repo validate-spec command and confirmed
   the runner refuses to execute the pending case (no fabricated result
   possible).
5. Wrote the case README (status, metric table, parameter grid, baseline,
   falsification, reference sources, pin semantics).

No sibling file was modified; all sibling reads were read-only.

## ③ Results

**Metric definition table (injected from spec.json).**

| Metric | Unit | Aggregation | Better | Scopes |
|---|---|---|---|---|
| `grad_rel_error_bf16_vs_centred_fd` | dimensionless | max | lower | l8,l40,l60 |
| `grad_rel_error_fp32_vs_centred_fd` | dimensionless | max | lower | l8,l40,l60 |
| `fp64_forward_diff` | dimensionless | max | lower | l8,l40,l60 |
| `negative_control_rejected` | indicator (0/1) | min | higher | l8,l40,l60 |

Aggregation is predeclared as worst-case for the error metrics (max over the
5 repeats: the gate must hold on every repeat) and as min for the negative
control (every repeat must reject).

**Acceptance criteria (12, injected from spec.json).**

| criterion_id | metric | scope | comparator | threshold |
|---|---|---|---|---|
| bf16_grad_fd_l8 | grad_rel_error_bf16_vs_centred_fd | l8 | <= | 0.01 |
| bf16_grad_fd_l40 | grad_rel_error_bf16_vs_centred_fd | l40 | <= | 0.01 |
| bf16_grad_fd_l60 | grad_rel_error_bf16_vs_centred_fd | l60 | <= | 0.01 |
| fp32_grad_fd_l8 | grad_rel_error_fp32_vs_centred_fd | l8 | <= | 1e-05 |
| fp32_grad_fd_l40 | grad_rel_error_fp32_vs_centred_fd | l40 | <= | 1e-05 |
| fp32_grad_fd_l60 | grad_rel_error_fp32_vs_centred_fd | l60 | <= | 1e-05 |
| fp64_forward_l8 | fp64_forward_diff | l8 | <= | 0.0 |
| fp64_forward_l40 | fp64_forward_diff | l40 | <= | 0.0 |
| fp64_forward_l60 | fp64_forward_diff | l60 | <= | 0.0 |
| negctl_rejected_l8 | negative_control_rejected | l8 | >= | 1.0 |
| negctl_rejected_l40 | negative_control_rejected | l40 | >= | 1.0 |
| negctl_rejected_l60 | negative_control_rejected | l60 | >= | 1.0 |

**Baseline number reconciliation (injected from spec.json
acceptance.baseline; source: the sibling phase-2 report, sections 3.3 and 6,
verified verbatim at spec time).**

| scope | L | steps | repeats | bf16 grad vs FD | fp32 grad vs FD | fp64 forward diff |
|---|---|---|---|---|---|---|
| l8 | 8 | 3 | 1 | 9.78e-04 | 4.54e-08 | 0 |
| l40 | 40 | 10 | 5 | 1.80e-02 | 3.28e-07 | 0 |
| l60 | 60 | 10 | 5 | 7.47e-03 | 3.40e-07 | 0 |

Known-failing baseline: `grad_rel_error_bf16_vs_centred_fd` at scope l40 is
1.80e-2 against the 1e-2 gate (verdict FAIL in the source report). The
expected first run of this case is red on exactly this criterion; the
implementation ticket turns it green (bf16 repaired below 1e-2) or the gate
permanently rejects bf16 from the production path.

**Contract validation output (in-repo validate-spec command, sanitized
path field).**

```json
{
  "valid": true,
  "spec": "tp_mixed_vjp_gate_l40l60 spec.json (case directory)",
  "benchmark_id": "tensorbench.mixed_vjp.tp_mixed_vjp_gate_l40l60",
  "status": "pending",
  "metrics_declared": 4,
  "criteria_declared": 12,
  "errors": []
}
```

**Pending refusal (in-repo run command on the pending spec).**

```
tensorbench: error: spec.benchmark.status is 'pending': this case has no
implemented workload and cannot be run
```

**Test suite tail (full run, in-repo pytest).**

```
2 failed, 346 passed, 5 skipped, 1 warning in 30.04s
```

The two failures are pre-existing on main (verified on the clean tree before
any change of this ticket; both in the CI-arch-matrix case test file, one of
them the stale case-index freshness check — see ⑤).

## ④ Result figures

No figures: this is a pure specification/contract ticket (no workload, no
measured field quantities, no comparison curves). The case is `pending`;
field plots and baseline-comparison curves will be produced by the
implementation ticket once the workload exists.

## ⑤ Caveats

- **No performance or accuracy conclusion.** The case is `pending`: no
  workload, no result.json, and the runner refuses to execute it. Any future
  result must come from the implementation ticket running the pinned
  configuration.
- **`==` encoding for the FP64 forward difference (explicit, per the
  ticket).** The agenda acceptance requires "FP64 forward difference 0"
  (bit-identical). The runner comparator set is {<=, <, >=, >} and has no
  `==` operator, so the spec encodes the requirement as `<= 0.0` on a metric
  that is non-negative by construction (max absolute relative difference) —
  mathematically equivalent to `== 0`. If the implementation cannot achieve
  bit-identity, the spec must be explicitly amended with a documented
  tolerance; silent relaxation is forbidden (and is itself a FAIL per the
  agenda acceptance). No tolerance was relaxed in this ticket.
- **Case index not regenerated (pre-existing staleness, out of scope).**
  The committed case index on main already predates several merged cases
  (it lists 4 of the 8 case directories), and the CI-arch-matrix test file
  hard-codes the old status distribution, so regenerating the index in this
  ticket would break that test. The new case will appear in the index when
  the index is regenerated (mechanical: run the in-repo build_index script);
  that is left to the ticket that owns the index mechanism.
- **Two pre-existing test failures on main** (both in the CI-arch-matrix
  case test file: the two-arch evidence criteria test and the case-index
  freshness test). Verified failing on the clean tree before this ticket's
  changes; not introduced and not fixed here (out of scope).
- **Spec-time pin semantics.** The sibling main commit is pinned in the spec
  (a3ce2ecd8823, 2026-12-28). The implementation ticket may re-pin when the
  gate test lands, but every run of this case must use one single set of
  pinned commits, and any re-pin has to be recorded next to the case.
- **L=8 baseline provenance.** The L=8 baseline row comes from the smoke
  configuration (3 steps, 1 repeat) in the source report; the case protocol
  runs 5 repeats, so the L=8 baseline is a provenance note, not a
  same-protocol comparison.
- **Reference numbers** (1.80e-2, 7.47e-3, 9.78e-4, 3.28e-7, 3.40e-7,
  4.54e-8, forward diff 0) were verified read-only in the sibling documents
  at spec time; they are cited as the agenda anchor source, not re-measured
  here.

## ⑥ Error judgement

No measured quantity exists to compare against a baseline: the workload is
not implemented (case status `pending`), so **no run error percentage can be
computed in this ticket, and none is claimed** — the reason is the missing
workload, not a measurement shortfall. The verifiable claims of this ticket
are contract-level and all hold:

| Check | Baseline | Result |
|---|---|---|
| spec validates against the in-repo spec contract | validate-spec exit 0, valid true, 4 metrics, 12 criteria | pass |
| pending spec refused by run (no fabricated result possible) | runner error on the pending spec | pass |
| baseline numbers in the spec match the cited sibling report verbatim | read-only cross-check of REPORT-phase2.md sections 3.3 and 6 | pass (7/7 values: 1.80e-2, 7.47e-3, 9.78e-4, 3.28e-7, 3.40e-7, 4.54e-8, forward diff 0) |
| known-failing baseline recorded | spec acceptance.baseline.known_failing | pass (bf16 l40: 1.80e-2 vs 1e-2, FAIL) |
| no new test failures introduced | full in-repo test suite before and after | pass (same 2 pre-existing failures, 346 passed) |
| site-information gate on every changed file | in-repo site gate scan, strict mode | pass (empty result on spec.json, README.md, this report) |

Explicit answer to "is the error < 3%": **not applicable as a run error** —
there is no measured key quantity in this ticket (pending case). The
contract-level reconciliation against the reference report shows a
**0 percent deviation** (all seven baseline values verbatim), which is
trivially below 3 percent. The three acceptance thresholds (1e-2, 1e-5, 0)
are predeclared contract values taken from the agenda, not measured errors.
