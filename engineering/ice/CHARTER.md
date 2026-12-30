# Engineering Charter — Icebreaker Continuous Navigation (ice)

> Scenario card for the **ice** industrial scenario of the Autonomous Engineering
> Maturation programme (CHARTER/PROTOCOL, blackboard `maturation/`).
> This file is the engineering problem statement; it is **not** a code deliverable.
> Pre-registered acceptance targets live in `acceptance.json`; they may not be
> relaxed after registration (PROTOCOL §0).

## 1. Engineering problem statement

An icebreaking tanker advances at constant speed through a **level ice sheet**
(continuous icebreaking mode). The coupled ice–ship–water system must be
predicted end-to-end: the ice sheet fails in bending/crushing ahead of the hull,
the broken fragments are submerged and pushed aside, and the resulting
**continuous icebreaking resistance** is the primary engineering quantity.

### 1.1 Reference ship (calibre)

The scenario is anchored to the **MT Uikku** icebreaking tanker, for which
published ice-basin model-test data exist (Hu & Zhou 2016, IJNAOE 8(2):169–176,
DOI 10.1016/j.ijnaoe.2016.01.004; model scale 1:31.56, full-scale resistance in
kN). Principal dimensions used by the ecosystem's empirical modules
(TensorIce `demo1_lindqvist`, TensorDEM brash-ice full-scale study):

| Quantity | Value | Unit | Status |
|---|---|---|---|
| Length between perpendiculars L | 105.0 | m | declared assumption (module head) |
| Moulded breadth B | 26.0 | m | declared assumption |
| Design draft T | 8.0 | m | declared assumption |
| Block coefficient Cb | 0.65 | – | declared assumption |
| Stem angle ψ | 30.0 | deg | declared assumption |
| Hull–ice friction μ | 0.05 | – | declared assumption |

> **Geometry gate**: any solver run that claims resistance agreement must first
> verify its own hull geometry against these L/B/Cb values (Cb = displacement /
> (L·B·T)); a geometry mismatch invalidates the comparison (see `acceptance.json`
> item G0).

### 1.2 Ice and operating envelope

Level-ice cases from the MT Uikku dataset (10 tests, sheets I–IV):

| Quantity | Range | Unit | Source |
|---|---|---|---|
| Ice thickness h | 0.63 – 1.04 | m | MT Uikku level-ice CSV |
| Flexural strength σ_f | 540 – 1029 | kPa | MT Uikku level-ice CSV |
| Compressive strength σ_c | 1748 – 5389 | kPa | MT Uikku level-ice CSV |
| Elastic modulus E | 929 – 2058 | MPa | MT Uikku level-ice CSV |
| Drift (advance) speed V | 0.2 – 1.0 | m/s | MT Uikku level-ice CSV (model-test drift) |
| Full-scale speed band | 2.0 – 5.0 | m/s | TensorDEM brash-ice full-scale study |

The **thin-ice / low-speed corner** (h ≤ 0.6635 m, V ≤ 2.0 m/s full-scale) is
explicitly in scope because the source paper notes it may involve **elastic
buckling** rather than the assumed bending failure — this is a known defect
candidate (see `defects.json` D1).

### 1.3 Target quantities and measurement conventions

| # | Quantity | Convention | Primary gate |
|---|---|---|---|
| T1 | Continuous icebreaking resistance — **mean** | time-average over a steady-state window of the total hull force in the advance direction, kN | `acceptance.json` R1 |
| T2 | Resistance — **fluctuation** | standard deviation (and max–min) of the same window, kN | `acceptance.json` R2 |
| T3 | Ice failure morphology — **broken length** | mean chord length of fragments produced per breaking cycle, m | `acceptance.json` M1 (report/pending) |
| T4 | Ice failure morphology — **fracture angle** | angle of the primary crack front relative to the hull centreline, deg | `acceptance.json` M2 (report/pending) |
| T5 | Ice accumulation (brash pile) | submerged/pushed-aside fraction and pile extent, report item | `acceptance.json` M3 |
| T6 | Ship response | hull force time history (for whipping/load statistics), report item | `acceptance.json` S1 |

**Steady-state criterion** (pre-registered, `acceptance.json`): the resistance
statistics are taken over a window of at least 10 breaking cycles or 60 s of
simulated time, and the window-mean must be stationary: |mean(last 50%) −
mean(first 50%)| / mean ≤ 10%.

## 2. Agent role boundaries (four + one)

| Role | Responsibility in this scenario | Forbidden |
|---|---|---|
| Engineering chief (this card) | Define problem, pre-register quantified acceptance, technical route, round plan | Write solver code; relax registered targets |
| Developer | Implement/repair algorithms in the solver repos (TensorDEM/TensorIce/TensorLBM/TensorFEM) | Claim "engineering-usable"; self-approve acceptance |
| Compute | Run real calculations, parameter/convergence sweeps, archive evidence | Mock or shrunken runs; discard failed cases |
| Verification | Independent benchmark, blind review, update maturity ledger and defect status | Same model family as developer; see developer self-assessment before fixing standards; modify pre-registered targets |
| Diagnosis | Error attribution, defect localisation, next-round falsifiable hypotheses | Modify code directly (hand to developer) |

**Verification independence** (PROTOCOL §2): the verification model family must
differ from the development model family. For this scenario the development
family is **discrete-element / particle** (TensorDEM); the verification family
is **analytical + empirical** (elastic-foundation plate solution, Lindqvist/Riska
formula family, and the experimental MT Uikku table). A verification run that
reuses the developer's DEM model is not independent.

## 3. Conclusion scope and safety statement

- **Scope of this card**: engineering acceptance for the *continuous icebreaking
  resistance + failure morphology + coupling stability* chain. It does **not**
  cover ice manoeuvring, ice whipping of the full hull, or polar-code
  classification.
- **Safety statement** (mandatory, CHARTER §1.4): ship and ice engineering
  involves safety-critical structures. Agent-computed results **do not replace**
  the professional review and sign-off required by law/regulation for
  shipbuilding and ice-class certification. Every deliverable that reports a
  resistance or load value must carry this statement.
- **Reference discipline**: experimental data (model tests / full-scale
  measurements) are the highest-qualification reference. Empirical formulas
  (Lindqvist, Riska, …) are **L2-only** references and must be labelled as such.
  Any "consistent with literature" claim must cite source, convention, and
  uncertainty qualification. Where no qualified reference exists in-repo, the
  gap is written explicitly and **establishing/importing a qualified reference
  dataset is the first item of Round 1** (see `rounds/ROUND_01.md`).

## 4. Maturity baseline (summary)

Full per-solver × capability × condition baseline in `baseline.json` /
`baseline.md`. Summary at registration time (2026-12-30):

| Solver | Capability | Condition | Level | Status |
|---|---|---|---|---|
| TensorDEM | ice.resistance.dem_straight_ahead | level ice, full-scale | L2 (claimed) | claimed — no independent verification |
| TensorDEM | ice_anisotropy (fabric/yield) | columnar ice | L1 | claimed |
| TensorIce | level-ice resistance (Lindqvist) | level ice | L2 | claimed — validation-set honest FAIL |
| TensorFEM | ice plate flexural (Kelvin anchor) | elastic-foundation plate | L1 | claimed |
| TensorLBM | FSI ice–fluid coupling | dry/intact control | L1 | claimed |

No entry is `verified` at registration: **no independent verification single
exists** for any ice capability in this scenario (PROTOCOL §3: `status:
claimed` until a verification single flips it).
