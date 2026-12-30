# Round 1 — current state and closure plan

**DONE —** Round 1 is registered as in progress. Adjudicated findings are converted into defects or excluded routes; unadjudicated lanes remain pending.

## 1. Round hypothesis and boundary

Round 1 tests whether parallel LBM diagnostic lanes plus FVM/OpenFOAM reference bands can localize the SUBOFF AFF-1 resistance error. It does not assume that any pending lane will succeed. Development and computation use `DEV_FAMILY_PLACEHOLDER`; independent verification uses `VERIFY_FAMILY_PLACEHOLDER`. Actual bindings remain outside the repository.

The round closes only when each claimed result has raw artifacts and an independent PASS / FAIL / INCONCLUSIVE verdict. A blocked or pending lane cannot be counted as mature.

## 2. Wave A — LBM diagnostic lanes

| Lane | Current state | Target mapping | Closure evidence | Independent verifier |
|---|---|---|---|---|
| SP0 | Six of seven headline claims confirmed. The challenger-predicted inventory defect was REFUTED; no qualified stationary main-anchor configuration exists. | `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-STAT-STATIONARITY`, `SUBOFF-REPORT-SIGNIFICANT` | Raw inventory and normalization recomputation; a same-configuration main-anchor run that satisfies stationarity and the resistance gate, or an explicit FAIL. | Verification Agent, different model family |
| H1 | All five cell-budget claims confirmed. The C_T portion remains HONEST-FAIL because startup non-finite populations are unresolved. The eight-level about-1e7-cell route is excluded. | `SUBOFF-CONV-GRID`, `SUBOFF-RES-LBM-ANCHOR` | At least three valid refinement levels with raw \(C_T(depth)\), total and component convergence, and no non-finite state. | Verification Agent, different model family |
| H2 | Archived arithmetic reproduced, but raw force histories and normalization inputs are missing from the repository. The 19x statistical-artifact explanation and 19x tangential-force claim were REFUTED. Production ladder remains blocked. | `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-STAT-STATIONARITY` | Controlled wall-model/viscosity-floor ladder with raw forces, documented normalization, force-closure audit and stationary windows. | Verification Agent, different model family |
| H3 | Pending; no verdict is inferred. | `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-CONV-STEP` | Mach-number/compressibility and precision sensitivity at the frozen anchor, with raw time series and a predeclared selection rule. | Verification Agent, different model family |
| H4 | Pending; no verdict is inferred. | `SUBOFF-RES-LBM-ANCHOR` | Domain-size and far-field boundary sensitivity matrix at fixed geometry and Reynolds number. | Verification Agent, different model family |
| H5 | Pending; no verdict is inferred. | `SUBOFF-CONV-GRID`, `SUBOFF-RES-LBM-ANCHOR` | Geometry-resolution study with at least three levels and a fitted or GCI-based error estimate. | Verification Agent, different model family |
| H6 | Hypothesis confirmed: existing short runs have large statistical uncertainty. Protocol-compliant long runs were blocked, so no long-run result is claimed. | `SUBOFF-STAT-STATIONARITY`, `SUBOFF-CONV-STEP` | At least two warm-up flow-throughs, eight post-warm-up flow-through blocks, raw time series and the full stationarity bundle. | Verification Agent, different model family |
| H7 | Not testable on the unstable setup: no run reaches stationary \(C_T\), and divergence occurs before the required warm-up/window. | `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-STAT-STATIONARITY` | A stable baseline first, then same-grid operator/closure comparisons with raw forces and uncertainty. | Verification Agent, different model family |
| H8 | Challenge disposition is REQUEST CHANGES. Five flow-throughs as a confirmation budget and the small-K speedup claim at both P values were REFUTED. | `SUBOFF-CONV-STEP`, `SUBOFF-STAT-STATIONARITY` | Same-batch throughput A/B plus an independent-length, protocol-compliant run; budget must use at least ten flow-throughs. | Verification Agent, different model family |

## 3. Wave B — independent challenges

| Challenge | Disposition | Conversion into this card |
|---|---|---|
| CH-SP0 | Six SP0 headlines CONFIRMED; the challenger's own inventory-defect prediction REFUTED. | `SUBOFF-D01` records the qualified-config gap. The REFUTED inventory route is retained only as an excluded note. |
| CH-H1 | All five cell-budget claims CONFIRMED; C_T startup failure remains. | `SUBOFF-D02` records missing grid evidence and excludes the eight-level about-1e7-cell route. |
| CH-H2 | Arithmetic reproduced; material provenance and interpretation defects found. | `SUBOFF-D08` records unresolved wall-model/viscosity-floor coupling and excludes the statistical-artifact and tangential-force routes. |
| CH-H8 | REQUEST CHANGES: 8 claims confirmed, 9 refuted, 7 unverifiable/not measured. | `SUBOFF-D10` records the invalid five-flow-through budget and excludes the unsupported small-K speedup route. |

These challenges are evidence inputs, not final acceptance verdicts. Independent verification of the engineering targets remains pending.

## 4. Multi-solver six-task register

All six tasks are **pending**. No result is predicted.

| Task | Target mapping | What counts as closure | Who verifies |
|---|---|---|---|
| Hub table | `SUBOFF-REPORT-SIGNIFICANT`, all reference-bearing targets | A source-qualified table with path, commit, SHA-256, units, Reynolds number, normalization and allowed use for every row. | Verification Agent, different model family |
| OF12 sensitivity matrix | `SUBOFF-RES-OF12-ANCHOR`, `SUBOFF-CONV-GRID`, `SUBOFF-CONV-RESIDUAL` | Predeclared sensitivity matrix with at least three grid levels, residual/continuity evidence and separate total, pressure and viscous convergence. | Verification Agent, different model family |
| Production mesh + reference field | `SUBOFF-RES-FVM-NATIVE-ANCHOR`, `SUBOFF-CONV-GRID` | Production-mesh run with saved final field, wall-force recomputation, stationarity evidence and an independent force comparison. | Verification Agent, different model family |
| Cp19 four transition strategies | `SUBOFF-CP19-REPORT` | Four strategy runs reporting all 19 tap deviations, relative-L2 norm, RMSE, maximum absolute deviation and reference qualification. No accuracy PASS gate. | Verification Agent, different model family |
| O-grid 459k–737k | `SUBOFF-RES-FVM-NATIVE-ANCHOR`, `SUBOFF-CONV-GRID` | At least three autonomous O-grids with raw forces, component convergence and a mesh-family comparison against the production mesh. | Verification Agent, different model family |
| LBM reference-band conversion | `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-GENERALIZATION`, `SUBOFF-REPORT-SIGNIFICANT` | Audited conversion between force, \(C_T\) and \(C_d\) with explicit areas, density, speed and Reynolds number; no cross-Re subtraction. | Verification Agent, different model family |

## 5. Closure workflow

1. The Compute Agent freezes the configuration and run order before execution.
2. Raw artifacts, configuration identity and failure records are preserved; failed runs remain visible.
3. The Development Agent may explain a result but may not issue the verdict.
4. The Verification Agent receives only artifacts, `acceptance.json` and `references.json`, independently recomputes the metrics and writes a verdict under `verdicts/`.
5. The ledger owner updates `baseline.json` and `defects.json` from the verdict. A target-level PASS does not imply scenario-level validation.
6. Any REFUTED route is appended to defect notes and is not rerun without a genuinely new, pre-registered hypothesis.

## 6. Round-level stop rule

Round 1 stops claiming progress when no lane can produce independent evidence. Blocked lanes are recorded as blocked or pending, not passed. The next round must target the highest-impact open defects and must not relax any pre-registered threshold.
