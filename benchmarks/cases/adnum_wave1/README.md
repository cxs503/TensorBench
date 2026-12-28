# adnum_wave1 case

TensorBench case wrapping the independent `benchmarks/reference/adnum_wave1`
reference benchmark (1D nonlinear diffusion, n=127, alpha=10) with
pre-registered acceptance criteria.

## Pre-registered criteria

- accuracy: `rms_residual < 1e-8`;
- wall clock: `time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp <= 2.0`
  (reference value 1.0 = no wall-clock penalty, tolerance 100%).

The criteria were frozen in `spec_baseline.json` before the optimised AD path
was added; `spec.json` keeps the identical criteria array (same criteria
SHA-256, prefix `49d8c06cf72449b7`).

## Reproduce

```sh
python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json \
    --output tensorbench-runs/adnum_wave1
```

The runner injects `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`,
`MKL_NUM_THREADS=1` and `PYTORCH_JIT=0` from `spec.execution.env`. The
`PYTORCH_JIT=0` setting avoids a TorchScript forward-AD decomposition
registration failure observed with the locally installed PyTorch build; all
differentiated operations in this case have native forward-AD formulas.

Direct workload invocation (writes `metrics.json` and `detail.json`):

```sh
cd benchmarks/cases/adnum_wave1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTORCH_JIT=0 \
    python3 run_case.py --ad-path local_ad_tangent_sparse_lu \
    --output metrics.json --detail detail.json
```

## Recorded results

| Run | Designated AD path | AD path median (ms) | Normalized FD-JVP median (ms) | Ratio | Acceptance |
|---|---|---:|---:|---:|---|
| baseline (`result_baseline.json`) | reference matrix-free `torch.func.jvp` | 200.151 | 50.720 | 3.9462 | failed |
| final (`result.json`) | element-local AD tangent + sparse LU reuse | 17.339 | 52.144 | 0.3325 | passed |

The new path keeps element-local derivatives under PyTorch automatic
differentiation (`torch.func.grad` + `vmap` over the implemented face flux) and
reuses the sparse LU factorization of the tangent for the Newton step instead of
re-running a matrix-free JVP per Krylov step. Its tangent action matches the
reference AD-JVP action to relative L2 difference
1.105e-15 (gate 1e-6), and
the manufactured-solution error stays at
7.363064140e-05.

Full analysis: `docs/research/REPORT_W1-AG-05.md`.
