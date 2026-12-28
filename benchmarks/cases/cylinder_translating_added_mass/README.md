# CYLINDER-TRANSLATING-ADDED-MASS-64 — translating-cylinder added mass (promoted TensorBEM case)

Promoted case for **TensorPhysics HPC agenda item AG-02** (2026-12): bring the
platform-verified BEM cylinder added-mass case into `benchmarks/cases` as a
first-class TensorBench case. This is the second ticket (W1-AG-02B); the first
ticket (W1-AG-02A) landed the case in TensorBEM.

## Status: experimental (real result, PASS)

The workload is **implemented and has a real result**. The sibling TensorBEM
case `CYLINDER-TRANSLATING-ADDED-MASS-64` is executed end-to-end on a pinned
read-only checkout and graded with the same 1% relative-error criterion:

- `spec.json` is the contract (metrics, acceptance, protocol);
- `pinned.json` pins the sibling TensorBEM commit;
- `workload.py` creates a temporary read-only worktree at the pinned commit,
  runs the sibling one-command reproduction, extracts the metrics and removes
  the worktree;
- `result.json` is the real TensorBench runner record of this run;
- `reference_artifact.json` keeps the sibling reference values, the primary
  result, the convergence table and the cross-check markers verbatim.

## Physics

A circular cylinder of radius `a = 1.0 m` in an unbounded, inviscid,
incompressible fluid of density `rho = 1025.0 kg/m^3` translates with unit
velocity perpendicular to its axis. The added mass per unit span is known in
closed form (Lamb, *Hydrodynamics*, 6th ed., Sec. 6.10):

    m_a = rho * pi * a**2 = 3220.132469929538 kg/m

The value is computed from the formula at run time by the sibling case
(`closed_form_added_mass`); no numeric constant is stored.

## Source and review

- **Source**: TensorBEM PR #1454 (merge `3b730fb9a77a`), case directory
  `benchmarks/cylinder_translating_added_mass/` — files `case.json`,
  `verdict.json`, `result.json`, `geometry_audit.json`, `run.py`, `README.md`,
  `tests/`.
- **Review**: TensorBEM PR #1455 (independent-model review) — APPROVE,
  6 PASS + A6 (note: parked case not named).
- **Pinned commit**: `3b730fb9a77ab71b26e90a20fe39a1f6d7f91bf1` (see
  `pinned.json`). Every run of this case uses this single commit.

## One-command reproduction

```bash
# from the TensorBench repo root, with TENSORBEM_REPO pointing at a TensorBEM checkout
TENSORBEM_REPO=<path-to-TensorBEM> python3 -m tensorbench run \
    --spec benchmarks/cases/cylinder_translating_added_mass/spec.json \
    --output tensorbench-runs/cylinder_translating_added_mass
```

The workload locates the sibling TensorBEM checkout (first hit wins:
`--tensorbem-repo`, `$TENSORBEM_REPO`, `$TENSORBEM_SRC`, or the sibling
directory `TensorBEM` next to this repository), creates a temporary read-only
worktree at the pinned commit, runs

    PYTHONPATH=src python3 benchmarks/cylinder_translating_added_mass/run.py --output <dir>

and removes the worktree afterwards. The sibling checkout is never modified.

## Result (this run, 64-panel default)

| quantity | value |
|---|---|
| added mass per unit span | 3220.116468 kg/m |
| closed form `rho*pi*a^2` | 3220.132470 kg/m |
| relative error | 4.969e-06 |
| criterion `relative_error <= 0.01` | **PASS** |
| symmetry error (max abs of A - A^T) | 1.96e-13 |
| condition number | 2.050 |
| max relative residual | 3.84e-16 |
| inscribed-polygon area / circle area | 0.99839439 |
| observed error order (32/64/128/256) | 2.86 |
| cross-check (Dirichlet energy, 64 panels) | 3209.816188 kg/m, rel. err 3.20e-03 |
| wall time (sibling case) | ~9 s |

Convergence (numbers from `result.json`):

| panels | added mass [kg/m] | rel. error vs `rho*pi*a^2` | inscribed-polygon ref. [kg/m] | rel. error vs polygon | cond |
|---|---|---|---|---|---|
| 32 | 3220.016031 | 3.616e-05 | 3199.951983 | 6.270e-03 | 2.103 |
| 64 | 3220.116468 | 4.969e-06 | 3215.021209 | 1.585e-03 | 2.050 |
| 128 | 3220.130373 | 6.512e-07 | 3218.846817 | 3.988e-04 | 2.025 |
| 256 | 3220.132202 | 8.335e-08 | 3219.810105 | 1.000e-04 | 2.012 |

## Run scale and time

CPU-only, single run, default scale (64 panels, radius 1 m, density
1025 kg/m^3). The sibling case reports ~9 s of wall time; the full TensorBench
run (worktree creation + sibling case + metric extraction + worktree removal)
takes ~12 s. Well under the 10-minute single-run budget.
