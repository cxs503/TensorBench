# Whole-building structural design roadmap — L2→L3→L4→L5

**Safety:** Every milestone remains subject to licensed professional review, signatures and seals. No milestone is a construction approval.

## 1. Milestone sequence

| Milestone | Purpose | Required evidence | Exit condition |
|---|---|---|---|
| Round 1 — L1→L2 bridge | Prove a synthetic one-storey portal case through a building-scenario workflow | Qualified code-formula and closed-form references; raw static and eigen outputs; idealization sweep; mutation and fail-closed tests; blind independent verdict | All Round 1 blocking targets pass in an independent `family_B` verdict |
| Round 2 — L2 expansion | Extend to regular multi-storey frames and complete global-analysis quality gates | Gravity, wind and seismic load cases; combinations; modal participation in both horizontal directions; per-storey drift; member-action recovery; mesh/discretization sensitivity; verified code-clause registry | All overall-analysis and code-check targets pass independently |
| Round 3 — L3 real building | Demonstrate engineering-scene usability on real complex geometry and real project conditions | Authorized design or as-built geometry; project load basis; governing code edition; validated independent reference; key-quantity error table; convergence evidence; licensed professional review record | `T-L3-REAL-BUILDING` and `T-L3-INDEPENDENT-REVIEW` pass; key quantities within 0.10 relative error |
| Round 4 — L4 product closure | Reproduce the complete delivery from geometry to drawing directory | Clean-environment run; analysis report; member check table; reinforcement schedule; drawing directory; hash manifest; input-change reruns; independent file read-back | `T-L4-END-TO-END` and `T-L4-INPUT-CHANGE` pass with no manual intervention |
| Round 5 — L5 industrial qualification | Demonstrate stability and generalization beyond one project | Multiple buildings and jurisdictions; regression fleet; failure recovery; performance and resource evidence; full provenance; actual engineering validation | Independent L5 review and documented production operating envelope |

## 2. Round 2 evidence requirements

- At least three regular multi-storey frame geometries with different height, bay count and mass distribution.
- Gravity, wind and seismic load cases with explicit units, combinations and source hashes.
- Cumulative effective mass of at least 0.90 in each principal horizontal direction.
- Every storey within the registered drift-angle limit.
- Member actions recovered with equilibrium and mesh-sensitivity checks.
- A machine-readable clause registry containing code edition, clause number, equation, units, limits and qualified reference for every enabled check.
- Member-check coverage and clause traceability both equal to 1.0.
- Independent verification from a model family different from development.

## 3. Round 3 L3 qualification requirements

L3 cannot be inferred from synthetic cases. The qualification package must contain:

1. authorized real-building geometry with stable member and storey IDs;
2. real project load basis and governing code edition;
3. a validated independent reference from published software, measured response or a professionally reviewed calculation;
4. reference qualification, uncertainty and allowed-use statement;
5. key-quantity error table for base shear, roof/storey displacement, periods and governing member actions;
6. convergence and sensitivity evidence for mesh, boundary conditions and material assumptions;
7. independent model-family verification with PASS;
8. licensed professional review and signed disposition.

If any item is missing, the result is `INCONCLUSIVE`, not L3.

## 4. Round 4 L4 closure requirements

The L4 reference project must run from a clean checkout and frozen environment with one command. The output directory must contain:

- overall analysis report;
- member check table;
- reinforcement schedule;
- construction-drawing directory and drawing index;
- manifest with input, code, artifact and output hashes;
- explicit review status and safety statement.

The following mutations must each invalidate and regenerate dependent outputs: column section, roof mass, seismic coefficient and drawing scale. A clean rerun must reproduce the same logical results and hash manifest within the registered numerical tolerances.

## 5. Failure and diagnosis policy

- A failed target enters diagnosis; it is never overwritten by a later pass without preserving the failed run.
- Two consecutive rounds without improvement require at least two competing causal hypotheses and a discriminating experiment.
- Diagnosis may recommend a new round but may not modify production code or relax targets.
- Only independent verification may close a `fixed-pending-verification` defect.

## 6. Current position

The current snapshot is before Round 1 execution. Primitive L1 evidence exists, but no independent building-scenario L2 verdict, real-building L3 package or end-to-end L4 delivery has been established.
