# REPORT W1-AG-05 — adnum_wave1 promoted to a pre-registered TensorBench case

Headline: DONE — case promoted with pre-registered accuracy and wall-clock
criteria; baseline AD-JVP/normalized-FD-JVP ratio 3.946;
new element-local AD tangent path reaches ratio
0.333 (gate <= 2.0) with
manufactured-solution error 7.363064140e-05.

## 1. 案例介绍

- Physical problem: 1D conservative nonlinear diffusion
  `-d[(1 + alpha u^2) du/dx]/dx = f` on `[0, 1]` with homogeneous boundary
  conditions and manufactured continuous solution `u = sin(pi x)`. Discretisation
  uses `n = 127` interior nodes (`h = 1/(n+1)`) and a conservative centred face
  flux.
- Case configuration: problem `diffusion`, `n = 127`, `alpha = 10.0`,
  finite-difference step `h_fd = 1e-5`, precision `float64`, single thread.
- Pre-registered criteria (identical array in `spec_baseline.json` and
  `spec.json`, criteria SHA-256 prefix
  `49d8c06cf72449b7`):
  - accuracy: `rms_residual < 1e-08`;
  - wall clock: `time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp <= 2`
    with reference value 1 (no wall-clock penalty)
    and 100% tolerance.
- Reference baseline recorded in `acceptance.reference`:
  AD-JVP 81.053 ms, normalized FD-JVP
  15.418 ms, analytic JVP
  8.331 ms, ratio
  5.257, manufactured
  relative L2 error 7.36306e-05.
- Execution environment recorded by the runner: Python 3.11.6,
  PyTorch 2.7.1, SciPy 1.16.0, NumPy 2.4.6,
  architecture loongarch64, torch threads 1,
  CUDA available False.

## 2. 怎么做的

1. Case packaging: added `benchmarks/cases/adnum_wave1/spec.json` following the
   specification contract (identity, workload, metrics, acceptance, execution,
   protocol). The workload (`run_case.py`) imports the reference
   `benchmark.solve` and `sensitivity.solve` functions directly; no solver logic
   is copied.
2. Runner wiring: `tensorbench/runner.py` now accepts an optional
   `spec.execution.result_filename` plain filename and writes an identical copy
   of the run result to it (covered by two new tests in `tests/test_runner.py`);
   default behaviour is unchanged.
3. Pre-registered baseline run: `spec_baseline.json` (designated AD path =
   reference matrix-free `torch.func.jvp`) was executed through the runner,
   producing `result_baseline.json` with accuracy PASS and wall-clock FAIL.
4. Reproducibility re-measurement: a second direct workload run of the same
   configuration (`detail_repeat.json`) was recorded to check measurement spread.
5. New low-overhead AD path (`ad_local_jvp.py`):
   - the implemented element face flux `F(u_l, u_r)` is differentiated by
     PyTorch automatic differentiation (`torch.func.grad` + `vmap`) over all
     faces;
   - the element-local derivatives are assembled into the tridiagonal tangent
     matrix as a sparse CSC matrix;
   - inside each outer Newton iteration the tangent is factorized once with
     `scipy.sparse.linalg.splu` and the factorization is reused to solve the
     tangent equation for the Newton direction (no per-Krylov-step jvp);
   - element-local stress/tangent derivatives remain AD-derived; no hand-written
     analytic Jacobian formula is used in this path.
6. Correctness verification: the local-AD tangent action `A v` is compared
   element-wise against the reference forward-mode AD action
   `torch.func.jvp(R, (u,), (v,))` on 3 deterministic probe vectors at
   `u = 0.3 * linspace(-1, 1, n)`; residual reconstruction is checked against
   the reference residual; the Newton solve is checked for convergence,
   RMS residual < 1e-8 and manufactured-solution error.
7. Timing protocol: same process, same machine, single thread, one warm-up and
   five timed repeats per backend, median reported; every sample is stored in
   the detail JSON. No iteration-count proxy is used for wall-clock claims.
8. End-to-end final run: the updated `spec.json` (only the designated
   `ad_path` and workload command changed; criteria untouched) was executed via
   `python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json
   --output tensorbench-runs/adnum_wave1`, producing `result.json` with both
   criteria passing.

Reproduce commands:

```sh
python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json \
    --output tensorbench-runs/adnum_wave1
cd benchmarks/cases/adnum_wave1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTORCH_JIT=0 \
    python3 run_case.py --ad-path local_ad_tangent_sparse_lu \
    --output metrics.json --detail detail.json
```

## 3. 计算结果数字表

### 3.1 Baseline run through the runner (`result_baseline.json`)

| Backend | Samples (ms) | Median (ms) | Min (ms) | Max (ms) | Newton | Krylov | Max RMS residual | Manufactured rel. L2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| reference_ad_jvp | 200.15, 199.54, 201.16, 200.73, 199.36 | 200.151 | 199.364 | 201.160 | 7 | 58 | 1.000100e-11 | 7.36306414e-05 |
| normalized_fd_jvp | 51.75, 50.72, 51.37, 50.69, 50.56 | 50.720 | 50.563 | 51.747 | 7 | 58 | 1.003767e-11 | 7.36306414e-05 |
| analytic_jvp | 24.22, 24.42, 24.87, 24.50, 24.21 | 24.420 | 24.207 | 24.868 | 7 | 58 | 9.851741e-12 | 7.36306414e-05 |

- Ratio (designated reference AD-JVP / normalized FD-JVP):
  3.9462.
- README reference ratio: 5.257;
  relative deviation 24.93%.
- Accuracy criterion: passed;
  wall-clock criterion: failed;
  overall: failed.

### 3.2 Re-measurement run (`detail_repeat.json`)

| Backend | Samples (ms) | Median (ms) | Min (ms) | Max (ms) | Newton | Krylov | Max RMS residual | Manufactured rel. L2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| reference_ad_jvp | 215.22, 205.46, 205.69, 205.50, 206.28 | 205.693 | 205.464 | 215.217 | 7 | 58 | 1.000100e-11 | 7.36306414e-05 |
| normalized_fd_jvp | 52.51, 53.60, 53.18, 52.58, 52.53 | 52.581 | 52.513 | 53.597 | 7 | 58 | 1.003767e-11 | 7.36306414e-05 |
| analytic_jvp | 24.62, 24.64, 24.59, 24.54, 24.59 | 24.593 | 24.537 | 24.638 | 7 | 58 | 9.851741e-12 | 7.36306414e-05 |

- Ratio: 3.9119 (relative
  deviation from README 25.59%).

### 3.3 Final run with the new AD path (`result.json`)

| Backend | Samples (ms) | Median (ms) | Min (ms) | Max (ms) | Newton | Krylov | Max RMS residual | Manufactured rel. L2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| reference_ad_jvp | 217.24, 209.12, 204.24, 204.01, 203.26 | 204.243 | 203.261 | 217.240 | 7 | 58 | 1.000100e-11 | 7.36306414e-05 |
| normalized_fd_jvp | 52.14, 52.14, 52.05, 52.27, 52.05 | 52.144 | 52.045 | 52.272 | 7 | 58 | 1.003767e-11 | 7.36306414e-05 |
| analytic_jvp | 24.59, 24.56, 24.61, 24.58, 24.56 | 24.580 | 24.557 | 24.612 | 7 | 58 | 9.851741e-12 | 7.36306414e-05 |
| local_ad_tangent_sparse_lu | 17.45, 17.28, 17.37, 17.24, 17.34 | 17.339 | 17.245 | 17.450 | 7 | 0 | 9.303404e-12 | 7.36306414e-05 |

- Designated AD path: `local_ad_tangent_sparse_lu`.
- Equal-accuracy time-to-solution ratio:
  0.3325 (gate <= 2.0).
- Median wall times: designated AD path 17.339 ms,
  reference AD-JVP 204.243 ms,
  normalized FD-JVP 52.144 ms,
  analytic JVP 24.580 ms.
- Ratio reference AD-JVP / normalized FD-JVP:
  3.9169;
  reference AD-JVP / analytic JVP:
  8.3095;
  designated AD / analytic JVP:
  0.7054.
- Worst RMS residual: 1.003767e-11.
- Manufactured-solution relative L2 error (new path):
  7.363064140e-05; relative deviation from README
  reference 5.6230e-05%.
- Element-wise correctness of the new tangent against the reference AD-JVP:
  relative L2 difference
  1.105e-15; worst component
  difference 2.477e-16
  (gate 1e-6).
- Acceptance: accuracy passed, wall clock
  passed; overall
  passed (score 1.0).

## 4. 结果图

![adnum_wave1 equal-accuracy timing and accuracy](../../benchmarks/cases/adnum_wave1/adnum_wave1_benchmark.png)

Panel (a): median solve wall time per backend for n=127, alpha=10 with the
baseline ratio 3.946 and
new ratio 0.333
against the pre-registered gate 2.0. Panel (b): manufactured-solution relative
L2 error of every backend against the README reference value
7.36306e-05. Figure and numbers are
generated from the recorded JSON artifacts by `make_report.py`.

## 5. 注意点

- Environment difference vs the reference README: the README was recorded with
  Python 3.13.5 / PyTorch 2.10.0+cpu / SciPy 1.17.0 / NumPy 2.3.5 on x86_64,
  while this run used Python 3.11.6 / PyTorch 2.7.1 /
  SciPy 1.16.0 / NumPy 2.4.6 on loongarch64.
  Absolute wall times are slower here (AD-JVP 2.52x, FD-JVP
  3.38x, analytic JVP 2.95x vs the README medians), and
  the FD path slowed more than the AD-JVP path, so the reference ratio shifted from
  5.257 to
  3.946 (deviation
  24.93%,
  i.e. beyond the 10% agreement band). Values are reported unchanged; the
  qualitative verdict (baseline ratio far above 2.0) is preserved.
- PyTorch JIT build limitation: on the locally installed PyTorch build,
  `torch.func.jvp` fails while importing the TorchScript JVP decomposition
  registry. Setting `PYTORCH_JIT=0` skips that optional import and forward AD
  works normally; the setting is declared in `spec.execution.env`. All
  differentiated operations in this case have native forward-AD formulas.
- The new path is not the hand-written analytic JVP lower bound: its local
  derivatives come from PyTorch AD over the implemented flux. It is also not
  the same linear-solver algorithm as the matrix-free JVP baselines: it reuses
  a sparse LU factorization of the exact AD-assembled tangent per outer Newton
  step instead of running GMRES with the frozen-coefficient preconditioner.
  This is why its wall time can be below the explicit analytic sparse JVP
  baseline, which still uses GMRES.
- Scope limits: only the single diffusion configuration n=127, alpha=10 was
  run (plus the same configuration for the baseline/repeat measurements); the
  remaining 96 reference configurations were not rerun, and all runs were CPU
  single-thread with no GPU or distributed execution.
- Metric definition note: the designated AD path changed from the reference
  matrix-free `torch.func.jvp` to the element-local AD tangent path between the
  baseline and final runs. The acceptance criteria, thresholds and reference
  baseline were not modified (same criteria SHA-256); the baseline result is
  preserved in `result_baseline.json` and the frozen specification in
  `spec_baseline.json`.

## 6. 误差判定

| Quantity | Measured | Reference / gate | Relative deviation | < 3%? |
|---|---:|---:|---:|---|
| RMS residual (final) | 1.003767e-11 | gate < 1e-8 | 1.004e-03 (ratio to gate) | yes (four orders below gate) |
| Manufactured rel. L2 (new path) | 7.363064140e-05 | 7.36306e-05 | 5.623e-07 | yes |
| New tangent vs reference AD-JVP | 1.105e-15 | gate 1e-6 | ratio to gate 1.105e-09 | yes |
| Baseline ratio vs README | 3.9462 | 5.257 | 24.93% | no — explained by different runtime/hardware; verdict unchanged |
| New equal-accuracy ratio | 0.3325 | gate <= 2.0 | margin 6.01x below gate | yes |

- Accuracy criterion `< 1e-8`: PASS (1.003767e-11).
- Wall-clock criterion `<= 2.0`: PASS (0.3325).
- Manufactured-solution error does not degrade: relative deviation
  5.623e-07 (< 3%).
- No accuracy criterion was relaxed; baseline failure under the same frozen
  criteria is kept visible in `result_baseline.json`.

## Verification appendix

- `python3 -m pytest tests/test_adnum_wave1_case.py tests/test_runner.py tests/test_evaluation_loop.py tests/test_reference_workload.py -q` — 29 passed in 5.50s.
- Site-information scan: every added/modified text file scanned with the strict
  site-information gate, output `[]`.
