# Round 1 plan — ship seakeeping

**Status:** planned. **Targets:** G0, R1-R5, C1, GEN1, Q1-Q4 and P1 in `acceptance.json`. No target may be relaxed during this round.

## 1. First item: reference and geometry gate

Before any accuracy run, establish/import a qualified oblique forward-speed reference for `Fr = 0.20/0.40`, `beta = 135 deg`, or record the cell as INCONCLUSIVE. Re-verify the Wigley III model-III manifest: `L = 3.0 m`, `B = 0.3 m`, `T = 0.1875 m`, `alpha = 0.2`, `Cb = 0.462222...`, volume `0.078 m^3`, mass `78 kg`. The legacy `Cb = 0.543` artifacts are not admissible substitutes.

## 2. Falsifiable hypotheses

| ID | Hypothesis | Falsifiable prediction | If falsified |
|---|---|---|---|
| H1 | The zero-speed short-wave pitch error is primarily a geometry/loading/convention mismatch. | Qualified model-III inputs and the declared convention reduce pitch RMS to <=0.10 and max to <=0.20 over all 13 trials, while heave RMS changes by <=0.01; refinement alone changes pitch by <=0.02. | Reject the geometry/convention explanation and compare excitation versus radiation error. |
| H2 | Radiation-coefficient error is the largest forward-speed contributor. | In the matched 19-case subset, measured radiation reduces heave and pitch RMS by at least 50% relative to native predictions, with residual error tracking A55/B55 more strongly than excitation-only substitution. | Move excitation, encounter-frequency and loading hypotheses ahead. |
| H3 | The power residual comes from coefficient asymmetry or DOF/phase scaling. | A reciprocity- and scaling-corrected export has symmetry A/B <=1e-3 and power residual <=1e-4, while RAO changes by <=1%. | Diagnose matrix assembly and the radiation solve rather than export formatting. |
| H4 | The panel ladder is adequate for the registered conditions. | Every case has >=3 panel levels, finest-pair amplitude change <=0.02 and phase change <=2 deg. | Declare the affected accuracy result not yet meaningful and refine first. |
| H5 | A scripted TensorShip-to-TensorBEM workflow can meet L4. | Four artifacts, zero manual steps, clean-rerun relative difference <=1e-12, changed-input output hash changes, and zero stale-cache hits. | Keep P1 open and assign the integration/platform gap. |

## 3. Discriminating experiments

| ID | Experiment | Targets | Estimated core-hours | Required artifact |
|---|---|---|---:|---|
| E0 | Reference and geometry provenance audit | G0, GEN1 | 32 | qualified oblique reference or explicit gap verdict; geometry/loading manifest |
| E1 | Zero-speed full-band rerun on 264/480/760 panels plus 760/1104/1512 short-wave rows | R1-R5, C1 | 96 | all 13 trials, signed amplitude and wrapped-phase errors, no exclusions |
| E2 | One-factor geometry/loading/convention ablation | G0, R1, R2, R5 | 32 | ablation table and valid-control bit-identity check |
| E3 | Reciprocity, damping and power-balance audit | Q1-Q3 | 8 | A/B/F exports, residuals and independent same-mesh diagnostic comparison |
| E4 | Forward-speed head-sea rerun and measured-coefficient substitution | GEN1, C1, Q1, Q3 | 128 | native/excitation/radiation/combined tables on >=3 meshes |
| E5 | Full Fr x heading matrix after E0 | GEN1, C1 | 128 | four per-condition scores on >=3 meshes; INCONCLUSIVE where reference is missing |
| E6 | L4 workflow prototype and changed-input rerun | P1 | 16 | geometry/config, RAO CSV, score table, report, manifest and rerun diffs |
| E7 | Ledger and stale-artifact evidence audit | GEN1, P1 | 4 | full catamaran worst-case table and corrected evidence wording |
| E8 | TensorViz capability audit | P1 | 4 | capability inventory and one real plot/export if supported |

**Budget:** 448 estimated core-hours; hard cap 640 core-hours. Heavy jobs go to the cluster queue without node pinning. Queue wait is normal. No mock, shrunken run or discarded failure is acceptance evidence.

## 4. Independent verification model

- **Development family:** three-dimensional frequency-domain boundary-element potential flow with uniform-flow forward-speed terms.
- **Verification family:** blind experimental-data adjudication plus analytical and invariant checks. A finite-volume free-surface implementation may add a different-family numerical check. BEM-to-BEM comparison, including Capytaine, is diagnostic only and cannot be the sole acceptance verdict.
- **Blind rule:** the verifier receives `acceptance.json`, qualified references and frozen run artifacts only. It does not receive developer self-assessments or developer tests.
- **Allowed verdicts:** PASS, FAIL, INCONCLUSIVE. The verifier does not modify the standard.

## 5. Stop rules

1. If E0 cannot register a qualified oblique reference, the oblique GEN1 cells remain INCONCLUSIVE.
2. Any run that drops a registered short-wave or otherwise unfavourable row is invalid and must be rerun.
3. If C1 fails, the affected accuracy result is not yet meaningful; refine before interpreting model error.
4. If Q1-Q3 fail, the affected tuple cannot be promoted even if a tank-data metric passes.
5. If R2/R5 or GEN1 shows no improvement across two consecutive rounds, the next round is a diagnosis round comparing at least two hypotheses.
6. A verdict that reuses the development BEM model as its sole basis is invalid.
7. At the 640 core-hour cap, stop and re-plan without changing the frozen gates.

## 6. Exit criteria

Round 1 closes only when every experiment has a traceable artifact and an independent PASS/FAIL/INCONCLUSIVE verdict against the frozen targets. A round may close with honest FAIL or INCONCLUSIVE results; it may not close by deleting cases, weakening comparators or converting missing evidence to PASS.
