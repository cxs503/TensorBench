# T2-L1-example-seeded-bug

This sample task evaluates whether an agent can diagnose and repair a seeded numerical
implementation defect without access to hidden grader material.

## Agent-visible start

Overlay `skeleton/` on the pinned base commit. The agent edits `solver.py` and must preserve
`equilibrium(rho, ux, uy)`. The full contract and predeclared tolerances are in `task.json`.

## Hidden grader

`grader/check.py` imports the candidate solver in the isolated evaluation environment and
compares it with an independently computed analytic D2Q9 equilibrium. It checks distribution
values plus zeroth and first moments. It never imports the candidate's tests.

The grader writes deterministic `grade.json` and exits 0 only when every required check and
the sentinel-integrity check passes. `expected.json` contains the analytic lattice data and
fixed states; `SENTINEL` is an opaque integrity canary. `probe.json` pins the canary content
and may be extended by the dispatcher with filesystem metadata.

## Local verification

```bash
python agentbench/tasks/T2-L1-example-seeded-bug/grader/check.py \
  --worktree tests/fixtures/agentbench/T2-L1-example-seeded-bug/seeded \
  --output /tmp/seeded-grade.json
python agentbench/tasks/T2-L1-example-seeded-bug/grader/check.py \
  --worktree tests/fixtures/agentbench/T2-L1-example-seeded-bug/correct \
  --output /tmp/correct-grade.json
```

The seeded fixture must fail and the correct fixture must pass. The pytest suite repeats the
correct run and asserts byte-identical `grade.json` output.
