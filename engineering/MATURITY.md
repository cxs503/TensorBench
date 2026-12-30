# L0–L5 engineering maturity rubric

## Assessment unit and evidence discipline

Maturity is assigned to one **solver × capability × condition × precision** tuple. The condition must state geometry, dimensionality, flow or structural regime, Reynolds or other governing dimensionless groups, boundary conditions, and loading. The precision statement must name the metric, criterion, reference, deviation when available, and the reference qualification. A result for one tuple says nothing automatic about another tuple in the same repository.

Repository-level completion percentages are prohibited. Counts of tasks, pull requests, lines of code, and unit tests are not maturity evidence. Evidence must be locatable and content-addressed: a repository-relative file path plus SHA-256, or an immutable URL plus the digest of the reviewed content. Missing evidence caps an entry at `L1 claimed`. An independent `verified_by` record is mandatory for `L3` and above.

## Levels

The six levels below are the canonical rubric for every scenario card and ledger entry. Scenario cards may add evidence requirements, but must not redefine a level.

### L0 — code runs

**Definition.** The code can run.

**Required evidence.** A real installation or import record and a non-mocked execution record that identify the inputs, command, version or commit, and result.

### L1 — algorithm is correct

**Definition.** The algorithm is correct for the stated capability and condition under analytical, conservation, or convergence-order checks.

**Required evidence.** The analytical solution, conserved quantity, or convergence reference; the error norm; the mesh or step ladder; the observed order or error table; and a test record capable of failing a wrong implementation.

### L2 — scientific computation is trustworthy

**Definition.** The computation is quantitatively validated against a qualified standard benchmark.

**Required evidence.** The benchmark identity and reference qualification, a quantitative comparison with signed deviations and units, mesh and time-step sensitivity, repeatability or uncertainty, and a traceable reference artifact.

### L3 — engineering scenario is usable

**Definition.** Real geometry and operating conditions meet the pre-registered engineering accuracy target and receive an independent adjudication of `PASS`.

**Required evidence.** All `L2` evidence plus the real geometry and condition definition, the frozen engineering metric and tolerance, the complete computation record, and an independent blind `PASS` verdict that does not modify the standard.

### L4 — engineering product is usable

**Definition.** The modeling → computation → post-processing → report workflow is reproducible end to end for the registered scenario.

**Required evidence.** All `L3` evidence plus versioned inputs, a scripted workflow, post-processing configuration, the generated report, clean-environment reproduction, user instructions, and an independent end-to-end walkthrough including failure paths.

### L5 — industrial production is usable

**Definition.** The capability is scalable, stable, traceable, and validated in real engineering use.

**Required evidence.** All `L4` evidence plus scale and performance records, long-run stability, multi-geometry and multi-condition robustness, full evidence lineage, monitoring and recovery, real engineering validation, and required professional review or sign-off.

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
