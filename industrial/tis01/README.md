# TIS-01–04 industrial solver qualification, first increment (2026-12-29)

This adds a capability-level **screen**, not a competing benchmark runner. Retain
TensorBench benchmark specifications, result schema, reproducibility and
independent isolated test runner as the source of evidence. A reviewed manifest
must reference a versioned benchmark protocol and exact implementation commit.
The domain authority approves its metrics and independently inspects the original
result's artifact hashes before providing the review. This screen does not
authenticate review identities, resolve URIs, validate artifact hashes, enforce
branch protection or authorize industrial release. These integrations are next
increment, not completed. No benchmark or CI absence is interpreted as success.

## TIS-01 initial audit
See public_matrix.json for 12 method scopes (private details excluded); public
source SHA and recent PR numbers are pinned. Query returned no open PRs; this is
a snapshot, not an assertion about all repositories or all PRs. Main push-run and
PR-run lookup are recorded; empty lists mean unknown. Archive claims are NOT
independent reproduction; this first increment does not rerun all solvers.

## TIS-02 and 03
Levels are cumulative and apply to one capability scope, revision and approved
protocol: L1 implementation, L2 analytic verification/convergence/invariants,
L3 physical experiment/engineering-scale/robustness, L4 blind experiment/
independent reproduction/delivery, L5 production history/customer acceptance.
Missing, wrong scope/revision/protocol, failed, correlation-only, nonfinite or
out-of-limit evidence blocks promotion. L3+ also requires exact-revision CI
success (caller must supply independently checked status). There is no automatic
engineering sign-off, especially for safety-related use.

Run `python -m tensorbench.industrial_gate POLICY REVIEWS --ci unknown --target 3`.
Nonzero exit means target not achieved. Policy criteria must enumerate the names
in LEVELS and each must contain a domain-approved protocol identifier; metric
specs are named {op, threshold}. Reviews are restricted to one per criterion.
The caller must supply reviewed, traceable evidence; metric-free criteria are
manual evidence reviews. Future integration should bind policy/review to signed
or governed records and reuse benchmark-result validation without changing
existing result schema.

## Actual CPU independent score recheck
Fetch exact three CSV files in recheck_bem.py from
https://github.com/cxs503/TensorBEM/tree/f2c5a2b57f9efcc105aa28620bc835131913ccb7/benchmarks/journee_added_resistance
into a directory, then:
`python industrial/tis01/recheck_bem.py /path/to/csvs`.
Git blob identity is checked, including original line endings. Do not redistribute
the tank dataset here. This independently recomputes normalized RMS/max on all
20 trials at all 3 resolutions (6 score rows), preserving repeated and negative
observations. It does not numerically rerun BEM or redo the peak gate; RMS/max
fail in every row, so no positive acceptance can result. Gate tests exercise this
real score and explicit adversarial mutations (not scientific measurements).

## TIS-04 convergence queue
Keep INFRA-01~08 as authoritative; exact existing ticket-to-module mapping
not yet recovered, so do not rename/duplicate or assign speculative INFRA IDs.
Reuse existing modules, register owner, version, downstream consumer, evidence,
and migration blocker before implementation:
- TensorPhysics: shared GEMM/VJP (Bench #67 re-pins real 9/9 pass), sparse and
  nonlinear solvers, time integration and coupling contracts; do not replace
  method-specific kernels or assume GEMM is always optimal.
- TensorCAD: geometry identity, units, mesh quality, local adaptivity.
- Specialist repositories: physics kernels, conservation and domain acceptance.
- TensorBench: benchmark specification, result record, recheck, qualification.
- TensorPlatform/Hub: governed execution, capability discovery, lease, provenance
  and CI status; do not grant scientific acceptance.
- TensorData/Viz: versioned references and traceable post-processing.

First four scenario queues (domain owners must predeclare tolerances, data
license, input envelope, uncertainties and independent review):
1. Ship resistance: LBM/FVM/CAD, SUBOFF high-Re three-grid and domain sensitivity,
   locked drag definition, pressure/friction split, matched tank input.
2. Whole building structural: FEM/Architect, load combinations, independently
   checked reactions, displacements, member/connection/foundation coverage,
   delivery consistency; no claim of code compliance from generic solver tests.
3. Continuous icebreaking: DEM/FEM/LBM/PD/MPM, ice material calibration separated
   from blind hull/speed/thickness combinations, clock/force/energy ledger.
4. Seakeeping: BEM/SPH/FEM/Ship, baseline hydrostatics and RAO amplitude/phase,
   heading/frequency and independent experiment, added resistance tested separately.

CI billing and missing evidence must remain separate from scientific failures.
Do not raise maturity based on PR counts, demos, correlated references or
calibration results. Run full solver suites and real CPU/GPU work before release.
