# Round 1 plan — L1→L2 whole-building bridge

**Task key:** `eng-building-r1-plan`
**Status:** DONE — plan pre-registered; computation and independent verification not yet run.
**Safety:** This synthetic case is not a real building, construction document or code-compliance certificate. Safety-related engineering still requires licensed professional review, signatures and seals.

## 1. Objective

Establish the first quantitative L2 bridge for the whole-building scenario by reproducing a hand-checkable one-storey portal-frame result through the developing building workflow. Round 1 does not claim L3 real-building usability.

## 2. Reference case: R1-PORTAL-1S1B

| Parameter | Value | Unit | Source |
|---|---:|---|---|
| Storeys | 1 | — | Project definition |
| Bays | 1 | — | Project definition |
| Storey height `h` | 4.0 | m | Project definition |
| Bay width | 6.0 | m | Project definition |
| Columns | 2 | — | Project definition |
| Square column side `b` | 0.45 | m | Project definition |
| Column inertia `I = b^4/12` | 0.0034171875 | m^4 | Closed form |
| Young modulus `E` | 3.0e10 | Pa | Project definition |
| Seismic weight `W` | 2.0e6 | N | Project definition |
| Gravity `g` | 9.80665 | m/s^2 | Project definition |
| Seismic coefficient `alpha_1` | 0.08 | — | Project-selected input |
| Equivalent seismic weight `G_eq = 0.85 W` | 1.7e6 | N | GB 50011-2010 (2016 edition), 5.2.1 |
| Base shear `V = alpha_1 G_eq` | 1.36e5 | N | GB 50011-2010 (2016 edition), 5.2.1 |
| Lateral stiffness `k = 2 * 12 E I / h^3` | 3.8443359375e7 | N/m | Closed form |
| Roof displacement `Delta = V/k` | 0.0035376721028298531 | m | Closed form |
| Roof mass `m = W/g` | 203943.24259558567 | kg | Closed form |
| Fundamental period `T = 2 pi sqrt(m/k)` | 0.45763987957761942 | s | Closed form |
| Drift angle `Delta/h` | 0.00088441802570746327 | rad | Closed form |
| Drift-angle limit | 0.0018181818181818182 | rad | GB 50011-2010 (2016 edition), Table 5.5.1 |

The idealization is a rigid roof beam with axially inextensible columns. Beam flexibility, axial deformation, cracking, P–Delta, torsion, soil–structure interaction and higher modes are excluded. These exclusions are part of the reference caliber and must not be silently removed.

## 3. Pre-registered targets

The normative targets are in `acceptance.json`. Round 1 blocking targets are:

| Target | Comparator | Condition | Reference |
|---|---|---:|---|
| `T-R1-BASESHEAR` | relative absolute error `<=` | 0.03 | `REF-R1-BASESHEAR` |
| `T-R1-ROOF-DRIFT` | relative absolute error `<=` | 0.03 | `REF-R1-ROOF-DRIFT` |
| `T-R1-PERIOD` | relative absolute error `<=` | 0.03 | `REF-R1-PERIOD` |
| `T-R1-DRIFT-ANGLE` | drift angle `<=` | 0.0018181818181818182 rad | `REF-R1-DRIFT-LIMIT` |

No target may be relaxed to obtain a pass.

## 4. Falsifiable hypotheses

### H1 — Workflow closure

A thin building-scenario adapter around TensorFEM frame and modal primitives can reproduce the rigid-beam portal reference for base shear, roof displacement and fundamental period within the pre-registered 0.03 relative-error limit.

- Disconfirming observation: any primary quantity remains outside 0.03 after two implementation iterations.
- Scope: synthetic one-storey linear idealization only.

### H2 — Beam-flexibility attribution

The dominant roof-displacement error of a finite-beam portal model is beam flexibility; increasing the beam-to-column inertia ratio from 10 to 100 to 1000 will reduce the displacement error monotonically toward the rigid-beam reference.

- Disconfirming observation: error does not decrease monotonically, or another parameter sweep produces a larger effect.
- Scope: linear static portal model with otherwise identical inputs.

### H3 — Traceability without numerics change

A machine-readable case manifest and clause registry can provide complete input, reference and output lineage without changing the numerical solver.

- Disconfirming observation: a mutated input fails to invalidate dependent outputs, or a missing clause does not fail closed.
- Scope: Round 1 workflow and evidence plumbing.

## 5. Discriminating experiments

| Experiment | Action | Observation | Hypotheses distinguished |
|---|---|---|---|
| E1 | Apply `V = 136000 N` at roof level; solve static response | Base shear and roof displacement | H1 |
| E2 | Assemble roof mass and solve the fundamental eigenproblem | Fundamental period | H1 |
| E3 | Sweep beam/column inertia ratio `10, 100, 1000` | Roof-displacement error versus ratio | H2 |
| E4 | Mutate `E` by +0.10 and rerun | Output scaling and new manifest hash | H3; detects hard-coded outputs |
| E5 | Remove the clause field from a synthetic invalid check record | Fail-closed validation result | H3; the invalid record is used only for negative validation, never as engineering evidence |

## 6. Computation plan and budget

| Item | Budget |
|---|---|
| Jobs | 5 short jobs: static, eigen, three-point inertia sweep |
| Cores per job | 2 |
| Wall-time per job | 10 min maximum |
| Total core-hour ceiling | 0.25 core-hour |
| Storage ceiling | 1 GiB |
| Queue policy | Submit through the normal compute queue; do not pin a node |
| Evidence | Preserve commands, environment, input hashes, raw outputs, failures and verdicts |

If a job exceeds the wall-time or core-hour budget, it is stopped and reported; the target is not relaxed.

## 7. Independent verification

- Development model family: `family_A` (symbolic placeholder).
- Verification model family: `family_B` (symbolic placeholder).
- Hard constraint: the two families must differ.
- Blind input package: artifact paths, `acceptance.json`, `references.json` and case inputs only.
- The verification agent must not receive the development self-assessment before issuing its verdict.
- The verification agent may add only verdict artifacts; it may not change targets, references or solver code.
- Verdict vocabulary: `PASS`, `FAIL`, `INCONCLUSIVE`.

## 8. Stop rules

1. If a reference qualification is incomplete, issue `INCONCLUSIVE`; do not compute a pass.
2. If any blocking target fails after two implementation iterations, stop the round and issue a diagnosis task.
3. If two consecutive rounds show no improvement, diagnosis must compare at least two causal hypotheses and design a discriminating experiment.
4. If a non-finite value, missing artifact or hash mismatch occurs, fail closed.
5. If the compute budget is exceeded, stop and report `BLOCKED`; do not substitute a reduced-scope run.
6. No stop rule permits lowering a pre-registered target.

## 9. Required Round 1 evidence bundle

- `case.json` with the exact R1-PORTAL-1S1B inputs and hashes;
- `run.py` one-command reproduction;
- `results.json` containing raw solver outputs and reference values read from `references.json`;
- `verdict.json` with PASS/FAIL/INCONCLUSIVE and per-target comparisons;
- convergence or idealization-sweep evidence for E3;
- mutation evidence for E4 and fail-closed evidence for E5;
- independent verification record from `family_B`.
