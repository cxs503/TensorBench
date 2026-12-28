# TP-AMR-SPHERE-RE100-CD — shell-AMR sphere drag accuracy-memory contract (spec-time)

Spec-time case for **TensorPhysics HPC agenda item AG-04** (2026-12): nested
shell AMR for the Re=100 sphere drag, with the accuracy-memory trade-off and
the conservation contract bound into one machine-checkable contract.

## Status: pending

The workload is **not implemented yet**. The AMR run, the checkpoint/resume
twin and the withheld-metadata contract probe are delivered by the TensorLBM
implementation ticket (the AG-04 implementation half, opened after this spec
lands; a 48-hour-class accuracy push). Until then:

- `spec.json` is the contract (five metrics, acceptance, falsification,
  baseline, related);
- **no `result.json` exists and none may be fabricated** — the case stays
  `pending` in `spec.json` and the runner refuses to execute it.

## What the case measures

| Metric | Reference | Tolerance | Comparator |
|---|---|---|---|
| `cd_rel_error_vs_schiller_naumann_1.0917` | 0 (Schiller–Naumann Cd(Re=100) = 1.0917) | 0.03 | `<=` |
| `memory_ratio_vs_uniform_r16` | 0 (lower bound; ceiling is 1% of the uniform R16 peak memory) | 0.01 | `<=` |
| `checkpoint_resume_bit_identical` | 1.0 (true; encoded 1.0/0.0) | — | `>=` 1.0 |
| `conservation_checks_per_interface` | 1 (at least one conservation check per refinement interface) | — | `>=` 1 |
| `withheld_metadata_refused` | 1.0 (true; encoded 1.0/0.0) | — | `>=` 1.0 |

All five criteria must pass; the case is falsified if any one fails.

## Baseline (read-only, verified at spec time)

From `TensorLBM/docs/amr-validation-2026-08.md` (Results matrix, sphere
Re=100, Schiller–Naumann Cd = 1.0917, 8000 steps):

| Scheme | Cd (dimensionless) | Cd rel. error vs 1.0917 | Memory saving |
|---|---|---|---|
| Uniform R16 (320×224×224) | 1.1403 | 4.452% | 0% |
| **L3 3-level shell (D3Q19)** | **1.1481** | **5.166%** | **99.4%** (0.6% of uniform memory) |
| L2 combo shell (cumulant) | 1.1576 | 6.03% | 97.0% |
| Cellwise adaptive | 8.03 | 636% | — (failed on the device; must not reappear) |

Checkpoint/resume was recorded bit-identical to an uninterrupted run
(segmented 8000-step run == single run, Cd 1.1481 both).

**Consequence for the first run:** the memory criterion is already met at
baseline (0.6% <= 1%), but the accuracy criterion is **not** (5.166% > 3%).
The expected first run is therefore **red on
`cd_rel_error_vs_schiller_naumann_1.0917`**; the implementation ticket must
drive the error to <= 3% without exceeding the 1% memory ceiling, and the
turn from red to green must be traceable in the result history.

## Increment over the baseline case LBM-SPHERE-DRAG-SN-RE100

This case references the **done** ledger case `LBM-SPHERE-DRAG-SN-RE100`
(TensorLBM, case directory `benchmarks/LBM-SPHERE-DRAG-SN-RE100`, verdict
PASS, mission 30330 round 3) — the same physics on a **uniform grid**:

- physics: D3Q19 BGK + BFL interpolated smooth wall + wet-node Ladd MEM force
  estimate, sphere at Re=100;
- resolution: two tiers, D=40 and D=60 (large verified domains, 280×280×320
  and 420×420×480 lattice units);
- reference: Schiller–Naumann Cd(Re=100) = 24/100·(1+0.15·100^0.687) =
  1.0917310910948732 (cited 1.0917; rel diff 2.8e-5);
- measured: Cd 1.1219804015117896 (D=40, +2.7708%) and 1.119462001144486
  (D=60, +2.5401%), both inside the case's 8% tolerance and the stricter 3%
  gate.

The increment of **this** case over that baseline is exactly three things:

1. **AMR stratification** — the uniform grid is replaced by the 3-level
   nested body-fitted shell (L1 shell 16 cells thick), so the fine region
   hugs the body and the wake instead of filling the domain;
2. **memory ceiling** — peak memory must stay <= 1% of the uniform R16 run
   (the baseline case has no memory contract at all);
3. **the contract** — checkpoint/resume bit-identity, one conservation check
   per refinement interface, and the fail-closed refusal to certify a
   frontend whose coupling metadata (subcycling, ratio, exchange_scheme,
   geometry_remesh_provenance, flux_inventory_ledger,
   refinement_decision_evidence) is withheld.

The baseline physics (Re=100 sphere, Schiller–Naumann reference) is **reused,
not recomputed**: this case does not re-run the uniform-grid baseline.

## Non-overlapping ledger entries

Per the AG-04 review ledger check (TensorPhysics
`docs/research/review_hpc_agenda_2026-12.json`):

- `LBM-SPHERE-DRAG-RE100` (TensorLBM, **parked**) — a different case id and a
  parked phase; it is not the Schiller–Naumann-anchored done case and has no
  case directory on the sibling `main`. No overlap with this case.
- `FVM-SPHERE-RE100-DRAG` (TensorFVM, **parked**) — a different solver family
  (finite volume, not LBM) and a parked phase. No overlap with this case.

## Falsification (per the agenda)

Falsified if accuracy below 3% needs more than 1% of the uniform memory, or
if any refinement path lacks conservation/interface evidence — i.e. if any of
the five criteria fails, including the checkpoint path diverging or the
contract certifying a frontend that has no interface conservation evidence.

## Reference sources (read-only, verified at spec time)

- `TensorLBM/docs/amr-validation-2026-08.md` — Results matrix (Cd 1.1481 /
  5.166% / 99.4% saving for the 3-level shell; 1.1403 / 4.452% for uniform
  R16; 636% cellwise-adaptive failure; bit-identical checkpoint/resume).
- `TensorLBM/benchmarks/LBM-SPHERE-DRAG-SN-RE100/` — done baseline case
  (case.json, run.py, verdict.json, REPORT.md).
- `TensorPhysics/docs/research/hpc_agenda_2026-12.json` — AG-04 hypothesis,
  benchmark anchor, acceptance and cost estimate.
- `TensorPhysics/docs/research/review_hpc_agenda_2026-12.json` — AG-04 review
  (PASS; baseline numbers verified; wave1.action=split).
- Schiller, L., & Naumann, A. (1933). Chemie-Ingenieur-Technik, 5(6),
  318–326 — Cd(Re=100) = 24/100·(1+0.15·100^0.687) = 1.0917310910948732;
  cross-checked against Clift–Gauvin (1.1092) and S-N with exponent 0.681
  (1.0685) in the baseline case verdict.
