# L0–L5 engineering maturity rubric

## Assessment unit and evidence discipline

Maturity is assigned to one **solver × capability × condition × precision** tuple. The condition must state geometry, dimensionality, flow or structural regime, Reynolds or other governing dimensionless groups, boundary conditions, and loading. The precision statement must name the metric, criterion, reference, deviation when available, and the reference qualification. A result for one tuple says nothing automatic about another tuple in the same repository.

Repository-level completion percentages are prohibited. Counts of tasks, pull requests, lines of code, and unit tests are not maturity evidence. Evidence must be locatable and content-addressed: a repository-relative file path plus SHA-256, or an immutable URL plus the digest of the reviewed content. Missing evidence caps an entry at `L1 claimed`. An independent `verified_by` record is mandatory for `L3` and above.

## Levels

### L0 — code runs

**Definition.** The implementation installs, imports, and executes a minimal real invocation.

**Required evidence.** Installation or import log, a non-mocked execution log, input files, command, version or commit identity, and CI or reproduction record. The evidence must show that the code path actually ran.

**Not sufficient.** A README claim, an empty smoke test, or a mocked solver result.

### L1 — algorithm is correct

**Definition.** The implementation satisfies analytical, conservation, invariance, or convergence-order checks for the stated capability and condition.

**Required evidence.** Analytical solution or conserved quantity, error norm definition, mesh or step ladder, observed order with error table, and test logs. The check must be capable of failing for a wrong implementation.

**Not sufficient.** Only unit tests with no numerical error or conservation measurement.

### L2 — scientific computation is trustworthy

**Definition.** The implementation agrees quantitatively with a qualified standard benchmark and has an independent recheck.

**Required evidence.** Standard benchmark identity and reference qualification, quantitative comparison table, signed deviations with units, mesh and time-step sensitivity, repeatability or uncertainty statement, and independent recheck evidence. The reference must be traceable to a registered file or an explicitly qualified source.

**Not sufficient.** Qualitative contour agreement, an unqualified literature number, or a comparison whose geometry and regime do not match.

### L3 — engineering scenario is usable

**Definition.** The solver meets a pre-registered engineering accuracy target on real complex geometry and operating conditions.

**Required evidence.** All `L2` evidence plus the scenario acceptance file, real geometry and condition definition, engineering metric and tolerance fixed before the run, complete computation record, and an independent blind verdict of `PASS`. The verifier must be from a different model family and must not modify the standard.

**Not sufficient.** A developer self-assessment, a simplified geometry standing in for the registered scenario, or a relaxed target.

### L4 — engineering product is usable

**Definition.** A user can reproduce the complete modeling → computation → post-processing → report workflow for the registered scenario.

**Required evidence.** All `L3` evidence plus versioned inputs, automated or scripted workflow, post-processing configuration, generated report, clean-environment reproduction, user-facing instructions, and an end-to-end independent walkthrough. Failure paths and input validation must be exercised.

**Not sufficient.** A solver API with manual undocumented post-processing.

### L5 — industrial production is usable

**Definition.** The capability is stable, scalable, traceable, and validated in real engineering use across the declared operating envelope.

**Required evidence.** All `L4` evidence plus multi-geometry and multi-condition robustness, scale and performance records, long-run stability, full evidence lineage, operational monitoring and recovery, real engineering validation, and required professional review or sign-off for safety-related domains.

**Not sufficient.** One favorable production run or an internal demonstration.

## Rating examples

### Example A — two-dimensional laminar flow at L4

- **Tuple:** `TensorLBM / cylinder drag and wake / 2D laminar cylinder, Re = 20, stationary no-slip wall / drag-coefficient deviation ≤ 3% against a qualified reference`.
- **Evidence:** analytical or conservation checks with observed order (`L1`); benchmark drag table, mesh sensitivity, and independent recheck (`L2`); a registered engineering workflow with blind `PASS` (`L3`); scripted mesh generation, solve, post-processing, and report reproduction from clean inputs (`L4`).
- **Boundary:** this rating does not transfer to three-dimensional turbulence, moving bodies, or high Reynolds number.

### Example B — three-dimensional high-Reynolds-number turbulence at L2

- **Tuple:** `TensorFVM / NACA0012 viscous drag / 3D turbulent flow, high Reynolds number, registered wall treatment / lift and drag deviations within the qualified benchmark envelope`.
- **Evidence:** conservation and refinement checks (`L1`); quantitative benchmark comparison, wall-resolution sensitivity, and independent recheck (`L2`).
- **Why not L3:** the registered real engineering geometry and condition have not received an independent blind `PASS`; wall treatment and turbulence-model uncertainty remain scenario-specific.

## Decision rules

1. Assign the highest level for which every required evidence item exists; otherwise assign the lower level and state the gap.
2. Keep unverified entries `claimed`. Only a verification role may set `verified`, `verified_by`, or `verified_at`.
3. A failed or inconclusive check is retained and lowers or blocks the affected tuple; it is not averaged away.
4. Reference qualification states source, regime, uncertainty, and any mismatch. A deviation without this qualification is not an acceptance result.
5. Safety-related ship and building calculations support engineering work but do not replace legally required professional review and sign-off.
