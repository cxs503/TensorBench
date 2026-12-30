# Round 1 — icebreaker continuous navigation (ice)

> Round registration per PROTOCOL §0. Pre-registered acceptance targets are
> **not** relaxed by this plan: every target below references `acceptance.json`
> by id and keeps its registered comparator/condition. Machine-readable
> companion: `ROUND_01.json` (same content, schema keys per PROTOCOL §0).

## Round identity

- `round`: `ice-r1`
- `scenario`: `ice` (icebreaker continuous navigation)
- `task_key` family: `eng-ice-r1-<plan|dev|run|verify|diag>`
- `registered_at_utc`: 2026-12-30
- `registered_by`: engineering-chief (this card)
- `dev_repos`: TensorDEM, TensorIce, TensorLBM, TensorFEM (solver repos; this
  card lives in TensorBench `engineering/ice/` and is **not** a solver change)

## Development vs verification model family (PROTOCOL §2)

| | Model family | Repos | Blind-review rule |
|---|---|---|---|
| **Development** | discrete-element / particle (bonded DEM, particle–fluid exchange) | TensorDEM, TensorLBM | — |
| **Verification** | analytical + empirical (elastic-foundation plate / Kelvin anchor; Lindqvist–Riska–Jeong–Keinonen formula family; experimental MT Uikku table) | TensorFEM (analytical anchor), TensorIce (empirical), TensorBench (reference registry) | verification single receives **only** the pre-registered `acceptance.json`, the qualified reference data, and the DEM run artifacts — **never** the developer's self-assessment or the developer's test suite |

A verification run that reuses the developer's DEM model is **not** independent
and is rejected at the gate (CHARTER §2).

## Falsifiable hypotheses (≥ 2; each with a discriminating experiment)

### H1 — thin-ice under-prediction is a missing buckling failure mode
- **Statement**: the two thin-ice/low-speed outliers (UIK-05 −40.1%, ODN-04
  −39.6%, both h ≤ 0.6 m, V = 2 m/s) are caused by the DEM bond-failure model
  assuming **bending-failure-only**; the source paper (Hu & Zhou 2016) notes the
  thin-ice corner may involve **elastic buckling** instead.
- **Falsifiable prediction**: adding a buckling-aware failure criterion (or a
  buckling-regime correction) to the DEM bond law recovers the thin-ice corner —
  per-case signed error for UIK-05/ODN-04 improves by **≥ 10 percentage points**
  (from ≈ −40% to within the R1 per-case cap of −40%… i.e. to |err| < 40%) —
  **and** the thick-ice cases (h ≥ 0.8 m) do **not** regress by more than
  5 percentage points (per-case |err| stays < 25%).
- **If falsified**: the outliers are not a failure-mode defect but a
  reference/geometry/scale-conversion error → the defect is re-attributed to
  `experiment-reference` or `geometry` (diagnosis category), not `other`.
- **Discriminating experiment**: **E1** (below).

### H2 — the DEM baseline is converged for the mean resistance
- **Statement**: the current particle spacing and time step are converged for
  the continuous-navigation mean resistance: halving the DEM time step and
  doubling the particle resolution each change the mean resistance by **< 5%**
  (acceptance **A2**).
- **Falsifiable prediction**: on test 302 (h = 1.04 m, σ_f = 669 kPa,
  V = 0.5 m/s), two finer time steps and two particle resolutions all give
  |ΔR_mean| < 5% vs the baseline.
- **If falsified**: the R1 agreement (10.1% self-claimed) is a **discretisation
  artefact**; R1 is declared *not yet meaningful* and the round is
  INCONCLUSIVE until the discretisation is resolved (diagnosis category
  `time-step` / `mesh`).
- **Discriminating experiment**: **E2** (below).

### H3 — the L2 (claimed) resistance capability survives independent verification
- **Statement**: the TensorDEM `ice.resistance.dem_straight_ahead` L2 (claimed)
  status is **not** an artefact of self-reporting: an independent verification
  (analytical plate + empirical formula family, blind to the DEM run) predicts
  the 10 MT Uikku level-ice cases with the same quality as the DEM claim —
  i.e. the independent family's MAPE vs the experimental table is **≤ 25%**
  (acceptance **R1**), and the DEM prediction lies inside the independent
  family's uncertainty band.
- **Falsifiable prediction**: the independent verification single returns
  MAPE ≤ 25% **and** the DEM per-case errors are within the family band.
- **If falsified**: the L2 claim is **refuted** → downgraded to L1, and the next
  round is a diagnosis round (not a re-run) per PROTOCOL §4.
- **Discriminating experiment**: **E3** (below).

### H4 — the full-window FSI coupling conserves mass and momentum
- **Statement**: a full-window (≥ 60 s / ≥ 10 breaking cycles) coupled
  DEM–LBM run conserves mass and momentum with no NaN: relative mass
  residual ≤ 1e-3, relative momentum residual ≤ 1e-2, NaN count = 0 over 100%
  of steps (acceptance **C1**), with CFL ≤ 0.5 and DEM dt ≤ 0.1 × contact
  duration (acceptance **C2**).
- **Falsifiable prediction**: the full-window run (not the 0.15 s control)
  passes both conservation gates.
- **If falsified**: the coupling is unstable (mass/momentum drift or NaN) →
  defect **D5** confirmed, diagnosis category `coupling`.
- **Discriminating experiment**: **E4** (below).

## Discriminating experiments

| # | Experiment | Discriminates | Targets | Artifact |
|---|---|---|---|---|
| E1 | 10-case DEM resistance sweep (baseline) + re-run of UIK-05/ODN-04 with a buckling-aware failure criterion | H1 (buckling) vs reference/geometry error | R1 (per-case ≤ 40% after D1), GEN1 | per-case signed error table, kN |
| E2 | Convergence sweep on test 302: 2 finer time steps × 2 particle resolutions | H2 (converged) vs discretisation artefact | A2 (|ΔR| < 5%) | convergence table (separate from experimental error) |
| E3 | Independent verification single: analytical plate (Kelvin anchor) + Lindqvist/Riska/Jeong/Keinonen family on the 10 cases, blind to DEM | H3 (L2 claim valid) vs self-claim | A1 (≤ 1% at ≥ 80 cells), R1 (MAPE ≤ 25%) | verification single `verdicts/r1_*.md` |
| E4 | Full-window coupled DEM–LBM run (≥ 60 s / ≥ 10 cycles) with conservation audit | H4 (stable) vs coupling instability | C1 (mass ≤ 1e-3, momentum ≤ 1e-2, NaN = 0), C2 (CFL, dt) | conservation audit + run record |

**Ordering**: E3 (cheap, analytical) runs first to fix the L1→L2 bending
reference; E2 (convergence) runs before E1 so that any R1 comparison is
interpreted against a known discretisation state; E4 (expensive, full-window)
runs last and only if E1/E2 are not blocked.

## Compute plan (job scale, core-hour cap)

| Experiment | Job scale | Est. core-hours | Cap |
|---|---|---|---|
| E3 (analytical + empirical verification) | 8 cores, ≤ 1 h | ≤ 64 | 64 |
| E2 (convergence sweep, 4 runs on test 302) | 128 cores, ~2 h/run | ~1024 | 1024 |
| E1 (10-case DEM sweep + 2 thin-ice re-runs) | 128 cores, ~2 h/run | ~2560 | 2560 |
| E4 (full-window FSI, 1 run) | 128 cores, ~8 h | ~1024 | 1024 |
| **Round 1 total** | — | **~5000** | **5000 (hard cap)** |

- All heavy computation is submitted to the cluster queue (no node pinning;
  scheduler dispatch, queue-wait is normal). No mock / shrunken runs: every
  experiment archives its run record and, on failure, its `status: failed`
  artifact (PROTOCOL §5).
- **Stop rule on budget**: if the 5000 core-hour cap is reached without closing
  a gate, the round stops and the engineering chief re-plans (no silent
  continuation).

## Stop rules (pre-registered)

1. **Two-round no-improvement**: if R1 MAPE does not improve across two
   consecutive rounds, the next round is a **diagnosis** round that must compare
   ≥ 2 competing attribution hypotheses and design a discriminating experiment
   (PROTOCOL §4).
2. **Verification FAIL**: if E3 returns FAIL, the L2 (claimed) entry is
   downgraded to L1 and the next round is a diagnosis round — **not** a re-run
   of the same model.
3. **Convergence FAIL**: if E2 shows |ΔR_mean| ≥ 5% on refinement, R1 is
   declared *not yet meaningful* and the round is INCONCLUSIVE until the
   discretisation is resolved.
4. **Budget exhaustion**: 5000 core-hour cap → stop and re-plan.
5. **Reference-gap**: if no qualified morphology reference (broken length /
   fracture angle) can be established in Round 1, M1/M2 remain
   `pre-registered-pending-reference` and are **reported**, not gated — this is
   a declared gap, not a pass.

## Round 1 acceptance checklist (what "round closed" means)

- [ ] A1: ice-plate bending failure vs Kelvin anchor ≤ 1% at ≥ 80 cells
      (independent verification single, E3).
- [ ] A2: convergence evidence — |ΔR_mean| < 5% on time-step halving and
      resolution doubling (E2), reported separately from experimental error.
- [ ] R1: MAPE ≤ 25% across the 10 level-ice cases; per-case ≤ 40% after D1
      (E1 + E3).
- [ ] R2: R_std relative error ≤ 30%; max–min reported (E1).
- [ ] R3: steady-state window ≥ 10 cycles / 60 s, stationarity ≤ 10% (all runs).
- [ ] C1/C2: full-window conservation + Courant run record (E4).
- [ ] GEN1: ≥ 2 operating conditions (h = 0.63 vs 1.04 m, or V = 0.2 vs
      0.5 m/s) both reported with per-condition error (E1).
- [ ] M1/M2/M3: morphology reported; reference-establishment attempted
      (Round-1 first item per CHARTER §3).
- [ ] Defect statuses updated **only** by verification singles
      (D1–D6: open → diagnosed → fixed-pending-verification → closed).

## Round 1 first item (per CHARTER §3)

**Establish / import a qualified reference dataset** for the two gated
quantities that currently have no in-repo reference:
1. **Failure morphology** (broken length / fracture angle): transcribe a
   published model-test fragment-size statistic (or in-repo imagery) into
   `references.json` with stated uncertainty and qualification
   (`experiment` or `literature-unquantified` — never a gate without
   qualification).
2. **Full-window FSI**: the 0.15 s control run is not a qualified reference for
   C1/C2; the full-window run (E4) is the reference-establishment action.

Until these are established, M1/M2 stay `pre-registered-pending-reference` and
C1/C2 are assessed on the conservation audit (self-consistency), not on a
reference value.
