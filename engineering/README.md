# Engineering maturity acceptance system

This directory is the entry point for evidence-based engineering maturation. It is an acceptance system, not a solver implementation. The unit of assessment is always **solver × capability × condition × precision**; a repository is never assigned a completion percentage.

## Roles and write permissions

| Role | Owns / may change | Must not change |
|---|---|---|
| Engineering chief | `engineering/<scenario>/acceptance.json`, `engineering/<scenario>/rounds/ROUND_<nn>.json`, scenario scope, pre-registered targets and stop rules | Solver code; registered targets after a round starts; verdicts |
| Developer | Solver source and developer tests in the relevant solver repository | Acceptance targets, reference data, verdicts, verified ledger entries, defect closure |
| Compute | Run scripts, `runs/` and `artifacts/`, raw logs, mesh/step ladders, archived failed runs | Mock or reduced runs presented as production runs; targets; verdicts; verified ledger status |
| Verification | `engineering/<scenario>/verdicts/`, independent recheck evidence, verified ledger fields, defect closure | Solver code, developer tests, reference data, pre-registered targets; acting in the same model family as the developer |
| Diagnosis | `engineering/<scenario>/diagnosis/`, root-cause hypotheses and discriminating experiments | Solver code; closing defects; issuing a verdict |

A role may prepare a change outside its write scope only as a proposal to the owning role. A developer implementation is reported as complete **pending independent verification**.

## Closed loop for one engineering problem

1. **Define.** The chief records the physical problem, geometry, boundary conditions, loads, reference qualification, uncertainty, and the solver × capability × condition × precision scope. Safety-related ship and building calculations do not replace required professional review or sign-off.
2. **Pre-register.** Before computation, create `engineering/<scenario>/rounds/ROUND_<nn>.json`. It must contain a falsifiable hypothesis, quantitative targets with comparators and units, the acceptance-file reference, development repositories, a compute plan with a core-hour ceiling, an independent blind verification plan, and a stop rule. Standards are frozen for the round.
3. **Develop.** The developer implements the smallest change needed by the hypothesis and adds regression tests. The development report states only what was implemented and what remains unverified.
4. **Compute.** The compute role runs the declared workload, mesh/step ladder, and repeats. Raw inputs, commands, environment, logs, results, and failed cases are archived. No failed case is discarded.
5. **Verify independently.** A reviewer from a different model family receives only the artifact, frozen standard, and qualified reference. The reviewer reruns or independently recomputes the evidence and issues exactly one verdict: `PASS`, `FAIL`, or `INCONCLUSIVE`.
6. **Diagnose.** A `FAIL` or `INCONCLUSIVE` opens a diagnosis task. The diagnosis separates geometry, boundary conditions, turbulence model, numerical dissipation, time step, reference mismatch, solver, coupling, and other causes, and proposes a falsifiable next-round hypothesis.
7. **Update and repeat.** Verification alone updates verified ledger fields and may close a defect when a matching `PASS` verdict file exists. The chief registers the next round from the diagnosis. Two rounds without improvement trigger the pre-registered escalation rule.

## Round and ledger bookkeeping

- Round files live at `engineering/<scenario>/rounds/ROUND_<nn>.json` and conform to `schemas/engineering_round.schema.json`.
- Defect registries live at `engineering/<scenario>/defects.json` and conform to `schemas/engineering_defect.schema.json`. A defect moves `open → diagnosed → fixed-pending-verification → closed`; only a verification role may perform the last transition, and only with a matching verdict artifact.
- The maturity ledger is `engineering/maturity_ledger.json` and conforms to `schemas/maturity_ledger.schema.json`. Every entry identifies the solver, capability, condition, precision metric and criterion, scenario slot, evidence digest, level, and claimed/verified status.
- File evidence is repository-relative and carries a SHA-256 digest. URL evidence must identify an immutable artifact and carry the digest of the reviewed content. A missing file or digest mismatch is a validation failure.
- An entry without evidence may be at most `L1` and `claimed`. An entry at `L3` or above requires `verified_by`; a `verified` entry also requires `verified_at`.
- Productivity metrics are recomputed from the ledger, round registries, and defect registries by `python -m tensorbench.productivity summary`; they are not transcribed into reports.

## Conclusion language

A conclusion states the measured quantity, signed deviation, units, reference source and qualification, uncertainty, and the exact verdict token when an independent verdict exists. For example: “Mean resistance coefficient deviation is −1.3% relative to the qualified towing-tank reference; independent verdict: PASS.” Do not replace this with a repository-level completion claim or an unqualified success phrase.

For non-default checkout layouts, the validator accepts `TENSORBENCH_ECOSYSTEM_ROOT`, a JSON mapping in `TENSORBENCH_REPO_ROOTS`, or repeated `--repo-root REPO=PATH` options. Validate the complete acceptance state with:

```bash
python -m tensorbench.maturity validate
```

Recompute productivity with:

```bash
python -m tensorbench.productivity summary
```
