# Engineering acceptance card for the SUBOFF resistance scenario: qualified references, pre-registered targets, evidence-based maturity baseline and round plan

**DONE —** the acceptance card is authored and machine-checkable. It does not claim that any solver has passed physical validation.

## 1. Engineering problem

The scenario is the DARPA SUBOFF bare hull AFF-1 without appendages, with length \(L=4.356\ \mathrm{m}\). The primary engineering question is whether TensorLBM and the TensorFVM native solver, with OpenFOAM Foundation 12 as an independent reference family, can predict total resistance and its pressure/viscous components accurately enough to support later engineering decisions.

Two Reynolds-number conditions are intentionally kept separate:

| Family | Main-anchor condition | Quantity | Frozen experimental reference | Normalization |
|---|---|---:|---:|---|
| TensorLBM | \(Re_L=1.1647\times10^7\), \(U=3.045508480\ \mathrm{m/s}\) | \(C_T\) | 0.003142 | Wetted area \(S=5.991554684\ \mathrm{m^2}\) |
| TensorFVM / OpenFOAM 12 | \(Re_L=1.3218\times10^7\), \(U=3.046\ \mathrm{m/s}\) | Total force | 87.40 N | Force; derived \(C_d\) uses frontal area \(0.2026829916389991\ \mathrm{m^2}\) |

The six-speed Liu & Huang 1998 Table 14 transcription is used only for the speed-specific force references recorded in `references.json`. The Cp candidate contains 19 upper-meridian taps at \(Re=1.2\times10^7\) with a trip at \(x/D=0.425\); it is a report-only reference until its uncertainty and covariance are established.

### In scope

- Main-anchor total resistance for TensorLBM, TensorFVM native and OpenFOAM Foundation 12.
- Pressure and viscous drag convergence, grid/step or sampling-window convergence, stationarity and residual evidence.
- Cross-speed generalization at three predeclared speeds.
- Cp 19-tap reporting without an unsupported accuracy gate.
- Evidence provenance, maturity grading and round-by-round closure.

### Out of scope

- Appendages, propeller-hull interaction, waves, manoeuvring, ice loads and full-scale extrapolation.
- Replacing class/statutory certification, model tests or engineering review.
- Changing solver code, experimental transcriptions or pre-registered thresholds in this task.

## 2. Agent roles and independence boundary

| Role | Responsibility | Permitted writes | Explicit prohibition |
|---|---|---|---|
| Development Agent | Implement the smallest solver or workflow change needed by a diagnosed defect. | Solver repository code and development tests. | Self-issuing acceptance verdicts; editing this card's frozen targets or references. |
| Compute Agent | Run the predeclared experiment, preserve raw artifacts and record configuration, seeds/order, resource use and failures. | Run artifacts and execution receipts. | Selecting favourable runs after seeing results; changing thresholds; substituting an unqualified run when admission is closed. |
| Verification Agent | Reconstruct the execution path independently, recompute metrics from raw artifacts and issue PASS / FAIL / INCONCLUSIVE. | `engineering/suboff/verdicts/` and ledger updates to `baseline.json` / `defects.json`. | Modifying `acceptance.json`, `references.json`, solver code or development tests; relying on development self-evaluation. |
| Diagnosis Agent | Compare competing attribution hypotheses using controlled evidence and propose the next falsifiable round. | `rounds/` diagnosis notes and defect updates. | Declaring a route successful without independent verification; repeating a REFUTED route as if new. |

Every target in `acceptance.json` carries distinct symbolic development and verification model-family fields. Actual family bindings live in the task system, not in this repository. A verifier from the development model family is not independent, regardless of agent or seat identity.

## 3. Normalization and comparison rules

1. **Do not mix coefficients.** \(C_T\) is normalized by wetted area; \(C_d\) is normalized by frontal area. The LBM frontal area \(0.0832565\ \mathrm{m^2}\) and the FVM replication frontal area \(0.2026829916389991\ \mathrm{m^2}\) are different documented geometries/parameters and are not interchangeable.
2. **Do not subtract different Reynolds numbers.** The \(Re_L=1.1647\times10^7\) LBM anchor and the \(Re_L=1.3218\times10^7\) FVM/OpenFOAM anchor are parallel reference tracks, not a convergence sequence.
3. **Use each speed's own reference.** Cross-speed generalization compares each simulated force with the force at the same speed. No pooled coefficient or cross-speed subtraction is allowed.
4. **Report components as well as totals.** A small total-drag change can hide cancellation between pressure and viscous components; both components must satisfy their own convergence criteria.
5. **Cp is report-only for now.** The candidate table has known correction discrepancies, an absolute 95% Cp uncertainty of 0.015, unknown covariance and an 11.9643% relative-L2 bound. No `<3%` Cp accuracy gate is permitted before qualification.

## 4. Pre-registration and conclusion language

`acceptance.json` is frozen at version 1.0. Thresholds, comparators, conditions and references may not be relaxed to make a result pass. A necessary change requires a new version, a reason recorded before new results are inspected, and preservation of the old version.

Allowed conclusions are:

- **Target-level:** `PASS`, `FAIL` or `INCONCLUSIVE`, always with the target id, raw-artifact identity, comparator, measured value and reference qualification.
- **Scenario-level:** a factual maturity statement such as “the main-anchor LBM target remains FAIL; the FVM native target is pending independent verification.”

Forbidden conclusions include “validation passed”, “basically compliant”, “close enough” or any statement that omits the reference qualification. A reporting item is not an accuracy PASS gate.

## 5. Evidence and maturity policy

Evidence is graded REAL, MOCK, STUB, WITHHELD or NOT_SUPPORTED. MOCK or STUB evidence cannot raise maturity. Maturity uses L0–L5 exactly as defined in [`../MATURITY.md`](../MATURITY.md); no completion percentage is used. Any entry without an independent verifier is capped at L2, and a claimed level is not a verified level.

The baseline is a snapshot, not a forecast. Pending multi-solver lanes remain pending. REFUTED claims are retained as excluded routes in `defects.json` so that later agents do not repeat them.

## 6. Safety and applicability

These are research and engineering-development results. They do not replace ship-class rules, statutory surveys, physical model tests, certification review or the judgement of a qualified naval architect. The card must not be used for construction, operation or safety-critical approval without independent engineering validation and the applicable regulatory process.
