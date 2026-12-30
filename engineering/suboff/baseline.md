# SUBOFF evidence-based maturity baseline

**DONE —** baseline recorded from repository evidence only. No pending lane is treated as a result, and no entry is independently verified.

## 1. Grading rules

- L0: code is runnable, but no quantitative accuracy evidence exists for the stated capability and condition.
- L1: algorithm correctness is supported by analytical, conservation, order or numerical-parity evidence; engineering accuracy is not independently accepted.
- L2: a standard benchmark has quantitative validation and independent review.
- L3: automated regression, uncertainty budget and cross-condition consistency are established.
- L4: boundary, failure-mode and operational-envelope robustness are established.
- L5: an independent, reproducible closed loop with rollback and audit trail is established.

An entry with `verified_by: null` is capped at L2. All entries below are `claimed`; none is a verification verdict. Maturity is not expressed as a percentage.

## 2. Baseline by solver, capability and condition

| ID | Solver | Capability | Condition | Level | Status | Evidence pointer |
|---|---|---|---|---:|---|---|
| SUBOFF-B01 | TensorLBM | AFF-1 total resistance | \(Re_L=1.1647\times10^7\); wetted-area \(C_T\) | L0 | claimed | TensorLBM `docs/suboff_accuracy/SP0_state_of_the_art.md` @ `9d455549f7f53b682e8f4df5e2bea7c9006fa0d8`; `SP0_analysis.json`; `CHSP0_claims.json` |
| SUBOFF-B02 | TensorLBM | Statistical stationarity | Main-anchor force time series | L0 | claimed | TensorLBM `docs/suboff_accuracy/H6_statistical_convergence.md` @ `9d455549f7f53b682e8f4df5e2bea7c9006fa0d8`; `CHSP0_claims.json` |
| SUBOFF-B03 | TensorLBM | Grid and step convergence | Main anchor | L0 | claimed | TensorLBM `docs/suboff_accuracy/H1_results.json`, `H1_cell_budget.json`, `CHH1_claims.json` @ `9d455549f7f53b682e8f4df5e2bea7c9006fa0d8` |
| SUBOFF-B04 | TensorLBM | Cp 19-tap reporting | \(Re=1.2\times10^7\); trip \(x/D=0.425\) | L0 | claimed | TensorLBM `examples/suboff_experimental_resistance.py` and `docs/suboff_accuracy/SP0_state_of_the_art.md` @ `9d455549f7f53b682e8f4df5e2bea7c9006fa0d8` |
| SUBOFF-B05 | TensorLBM | Cross-speed generalization | 5.92, 15.00 and 25.00 kn | L0 | claimed | TensorLBM `src/tensorlbm/suboff_reference_data.py` and `docs/suboff_accuracy/SP0_state_of_the_art.md` @ `9d455549f7f53b682e8f4df5e2bea7c9006fa0d8` |
| SUBOFF-B06 | TensorFVM-native | AFF-1 total resistance | \(Re_L=1.3218\times10^7\); force | L1 | claimed | TensorFVM `docs/verification-openfoam-suboff/standalone.md` @ `5510419edd1ed1f34614f67dc00c6537f143c6a7` |
| SUBOFF-B07 | TensorFVM-native | Grid convergence | \(Re_L=1.3218\times10^7\); four autonomous O-grids | L1 | claimed | TensorFVM `docs/verification-openfoam-suboff/standalone.md` @ `5510419edd1ed1f34614f67dc00c6537f143c6a7` |
| SUBOFF-B08 | OpenFOAM Foundation 12 | AFF-1 reference band | \(Re_L=1.3218\times10^7\); four-grid \(C_d\) band | L2 | claimed | TensorFVM `docs/verification-openfoam-suboff/grid-study/README.md` @ `3d6a356d034d8309a8b7b97252614186273a27b6`; `benchmarks/suboff_aff1_validation.json` @ `5510419edd1ed1f34614f67dc00c6537f143c6a7` |
| SUBOFF-B09 | OpenFOAM Foundation 12 | Grid convergence | \(Re_L=1.3218\times10^7\); 382k to 1.38M cells | L1 | claimed | TensorFVM `docs/verification-openfoam-suboff/grid-study/README.md` @ `3d6a356d034d8309a8b7b97252614186273a27b6` |
| SUBOFF-B10 | TensorFVM-native | Cp 19-tap reporting | \(Re=1.2\times10^7\); trip \(x/D=0.425\) | L0 | claimed | TensorFVM `benchmarks/suboff_aff1_validation.json` @ `5510419edd1ed1f34614f67dc00c6537f143c6a7`; `docs/verification-suboff-reference/README.md` @ `3d6a356d034d8309a8b7b97252614186273a27b6` |
| SUBOFF-B11 | TensorFVM-native | Cross-speed generalization | 5.92, 15.00 and 25.00 kn | L0 | claimed | TensorFVM `benchmarks/suboff_aff1_validation.json` @ `5510419edd1ed1f34614f67dc00c6537f143c6a7`; `docs/verification-openfoam-suboff/grid-study/README.md` @ `3d6a356d034d8309a8b7b97252614186273a27b6` |

The machine-readable source of truth is `baseline.json`; it includes per-evidence SHA-256 values and explicit limitations.

## 3. Interpretation

- The LBM main anchor is not mature: the nearest archived configuration is non-stationary and outside the pre-registered gate.
- The native FVM solver has numerical and cross-solver evidence, but no independent physical-validation verdict. It therefore remains at L1.
- The OpenFOAM reference band has quantitative experimental comparison in an independent solver family, so it is recorded at claimed L2. Independent verification is still pending.
- Total-drag convergence alone is insufficient. The OpenFOAM and native FVM studies both show pressure-component changes that require the pre-registered component criterion to be applied.
- Cp 19-tap work is at L0 because only a candidate reference exists; no solver result has been produced.
- Cross-speed generalization is at L0 for both solver families because no three-speed acceptance bundle exists.

## 4. Update discipline

Only an independent Verification Agent may move an entry to `verified`, and only after adding a verdict under `verdicts/` that binds the raw artifacts, acceptance target and reference qualification. A failed or inconclusive verdict may lower maturity. Development self-evaluation cannot raise it.
