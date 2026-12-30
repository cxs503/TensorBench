# Engineering acceptance card for the whole-building structural design scenario: reference building, code-check scope, pre-registered targets, maturity baseline and round plan

**Status:** DONE — acceptance card defined; no solver capability is declared engineering-ready by this card.

## 1. Engineering problem statement

### 1.1 Scope and building type

The scenario is the structural design of a regular reinforced-concrete moment-frame building. The first executable reference is a **synthetic one-storey, one-bay plane portal frame** used only to bridge L1 algorithm evidence to L2 scientific-computing evidence. It is not a real building and must not be used as a construction document.

The later engineering scope is a regular reinforced-concrete frame building with:

- 3–12 storeys and 18–40 m total height;
- rectangular regular floor plates with no major vertical stiffness discontinuities;
- gravity, wind and seismic load cases;
- global analysis producing modal periods, storey drift, base shear and member actions;
- code checks, reinforcement schedules and a construction-drawing delivery directory.

Round 1 is deliberately narrower: one storey, one bay, linear elastic response, small displacement, a rigid-beam idealization and a single horizontal seismic action. Real-building L3 qualification is deferred until after Round 3.

### 1.2 Load cases and code scope

| Stage | Load cases | Code scope | Status |
|---|---|---|---|
| Round 1 | Horizontal seismic action represented by a code-formula base shear | GB 50011-2010 (2016 edition), §5.2.1 for base shear; Table 5.5.1 for the elastic interstorey drift-angle limit | Pre-registered L2 reference |
| Round 2 | Gravity, wind and seismic; load combinations; modal participation and drift | GB 50011-2010 (2016 edition) for seismic global response; GB 50010-2010 (2016 edition) as the candidate reinforced-concrete design code | Clause registry must be independently verified before any check is enabled |
| Round 3 and later | Real-building load cases and combinations required by the project jurisdiction | Project-specific code edition and national annex, registered before computation | Not yet qualified |

No clause-specific member-design implementation is claimed by this card. A future member check is admissible only when its code edition, clause number, input units, equation, limits and independent reference are recorded in a machine-readable clause registry.

## 2. Deliverable definitions

| Deliverable | Minimum content | Acceptance evidence |
|---|---|---|
| Overall analysis report | Model identity, units, geometry hash, mesh/discretization, material data, load cases, combinations, solver version, convergence evidence, periods, participating mass, base shear, storey drift, member actions, failures and limitations | Reproducible run manifest plus independent comparison to registered references |
| Member check table | One row per designed member and per governing check; demand, resistance, utilisation, code edition, clause number, units, input hashes and verdict | 100% member coverage and 100% clause traceability |
| Reinforcement schedule | Member ID, governing action envelope, code clause, bar diameter, spacing/count, length, anchorage/hooks/stirrups, drawing reference and source hashes | 100% traceability to member actions and clauses |
| Construction-drawing directory | Drawing index, source model revision, sheet IDs, file hashes, units, scales, structural drawings, schedules and explicit review status | End-to-end rerun from geometry to directory; input-change propagation; independent file read-back |

Every deliverable must carry the safety statement in §6 and must distinguish `coordination-draft`, `engineering-reviewed` and `construction-approved` states. This card never authorises the last state.

## 3. Agent responsibility boundaries

| Role | Responsibility | Prohibited |
|---|---|---|
| Engineering lead | Define the problem, references, pre-registered targets, round plan and stop rules | Writing solver code; relaxing a registered target |
| Development | Implement algorithms, adapters, schemas and tests | Declaring engineering usability; approving its own work |
| Computation | Execute real runs, refinement studies and evidence archival | Using mock or reduced-scope results as full-scale evidence; discarding failures |
| Verification | Independently compare artifacts with pre-registered references; issue PASS/FAIL/INCONCLUSIVE | Sharing the development model family; changing targets, references or solver code |
| Diagnosis | Attribute error and propose falsifiable next-round hypotheses | Directly modifying production code |

The verification task receives only artifacts, pre-registered targets and qualified references. It must not receive the development self-assessment before issuing its verdict.

## 4. Conclusion language and evidence rules

- Verdicts are only `PASS`, `FAIL` or `INCONCLUSIVE`.
- `PASS` requires an independent verification record from a different model family.
- A repository flag, README statement or development test is not independent validation.
- References must state source, version, clause or equation, units, uncertainty, qualification and allowed use.
- A code-formula hand calculation is an L2 reference at most; it is not L3 real-building evidence.
- Missing evidence is `WITHHELD` or `NOT_SUPPORTED`, never a silent pass.
- Failed runs remain in the evidence bundle.

## 5. Pre-registration and change control

`acceptance.json` is the normative target register. Once registered, a target may be clarified only to remove ambiguity without weakening its comparator, condition, scope or reference. Any numerical relaxation requires a new scenario revision and a new round; it must never be applied retroactively to make a failed round pass.

## 6. Safety statement

**This scenario is safety-related. Tensor ecosystem calculations, acceptance cards, automated checks and generated drawings do not replace legally required professional review, licensed engineering judgement, official calculation checks, signatures or seals. This card is not a construction approval or a certificate of code compliance. No output from this scenario is a construction approval or a certificate of code compliance.**

## 7. Current conclusion

The audited snapshot supports primitive finite-element frame, modal, geometry and remote building-model capabilities. It does **not** yet support a verified end-to-end whole-building structural design workflow. Round 1 therefore targets L1→L2 on a synthetic, hand-checkable portal frame; L3 real-building qualification is explicitly deferred.
