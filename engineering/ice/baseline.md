# Maturity Baseline — icebreaker continuous navigation (ice)

> Baseline at registration (2026-12-30), by **solver × capability × condition ×
> precision** (CHARTER §2, PROTOCOL §3). No entry is `verified` at registration:
> **no independent verification single exists** for any ice capability in this
> scenario. The canonical L0–L5 definitions and evidence requirements are in
> [`../MATURITY.md`](../MATURITY.md); this card does not redefine them.
> `status: claimed` means the evidence is self-reported and awaits an independent
> verification single.
> Machine-readable form: `baseline.json`.

## Baseline table

| Solver | Capability | Condition | Precision | Level | Status | Evidence (in-repo, sha256) |
|---|---|---|---|---|---|---|
| TensorDEM | ice.resistance.dem_straight_ahead | level ice, full-scale (MT Uikku + ODEN, 12 pts) | mean \|err\| vs measured = 10.1% (self-claimed); 2 thin-ice outliers −40% | **L2** (claimed) | claimed | `benchmarks/verified/dem_brash_ice_fullscale/results.json` (5888d97b…) |
| TensorDEM | ice_anisotropy (fabric / yield surface) | columnar ice | σ∥/σ⊥ = 3.5 (band 3–5); 45° error 2.67% | **L1** | claimed | `MATURITY_EVIDENCE.md` (6d8e9b2e…) |
| TensorIce | level-ice resistance (Lindqvist empirical) | level ice, 10 MT Uikku cases | calibration MAE 10.9% (pass); validation MAE 22.3% (FAIL >15%); test 401 +79% | **L2** | claimed | `runs/demo1_lindqvist/results.json` (a18d1431…) |
| TensorFEM | ice-plate flexural (elastic-foundation, Kelvin anchor) | plate, radius/length = 0.3 | centre-moment error: 40c −0.94%, 80c −0.068%, 120c −0.023% | **L1** | claimed | `benchmarks/artifacts/ice_plate_flexural_limit/evidence.json` (2e8cb245…) |
| TensorLBM | FSI ice–fluid coupling (DEM↔LBM exchange) | dry / intact control, 0.15 s | peak tool force 6.82 N (dry) vs 13.73 N (intact); broken bonds 29 vs 0 | **L1** | claimed | `docs/assets/ice-coupling/dry.json` (344b53d9…), `intact_control.json` (2f7dd98e…) |

## Reading rules

1. **L2 (claimed) is the ceiling** for any entry without an independent
   verification single, as required by `MATURITY.md`. The TensorDEM
   resistance entry is *claimed* L2 — its `WITHHELD→REAL` upgrade is
   self-reported and **not** an independent verification.
2. **No percentage** is written as a maturity level; percentages appear only as
   precision evidence under a level.
3. **Thin-ice corner** (h ≤ 0.6 m, V ≤ 2 m/s): the two −40% outliers (UIK-05,
   ODN-04) are the single largest precision gap in the baseline and are tracked
   as defect **D1** (see `defects.json`).
4. **Morphology** (broken length / fracture angle / accumulation): **no
   baseline entry exists** — no solver has a verified morphology capability and
   no qualified reference is in-repo. This is the Round-1 reference-establishment
   gap (M1/M2).
5. **FSI full-window**: the TensorLBM coupling evidence is a 0.15 s control run;
   no full-window (≥ 60 s / ≥ 10 cycles) coupled run exists. This is the
   coupling-stability gap (C1/C2).

## Baseline → Round-1 mapping

| Baseline gap | Acceptance target | Round-1 action |
|---|---|---|
| No independent verification of DEM resistance | R1 | Independent verification single (analytical + empirical family) |
| Thin-ice −40% outliers | R1 (per-case ≤ 40%) | Diagnose buckling vs bending (hypothesis H1) |
| No convergence study | A2 | Time-step / particle-resolution sweep (hypothesis H2) |
| No morphology reference | M1/M2 | Establish/import qualified fragment-size reference |
| No full-window FSI run | C1/C2 | Full-window coupled run with conservation audit |
| Validation-set FAIL (TensorIce) | R1 (L2 context) | Re-calibrate or re-scope the empirical path |
