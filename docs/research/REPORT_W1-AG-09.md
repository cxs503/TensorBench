# W1-AG-09 — runner device/precision fields and a dual-record stencil2d5pt case

Status: DONE. All numbers below are computed from the two committed result
JSON files (`benchmarks/cases/stencil2d5pt/cpu.result.json`,
`gpu.result.json`); nothing is hand-copied.

## 1. Case introduction

The case is the 2-D five-point FTCS diffusion stencil from
`benchmarks/reference/stencil2d5pt/`, rewritten once in torch so that the CPU
and accelerator records differ only by the device the tensors live on
(`--backend cpu|cuda|auto`). Physics: `u_t = alpha (u_xx + u_yy)` on the
periodic unit square, initial condition `u(x,y,0) = A sin(kx) sin(ky)` with
`k = 2*pi/L`; the closed-form solution is

    u(x,y,t) = A * exp(-2*alpha*k^2*t) * sin(kx) * sin(ky),

which is the pre-registered reference (an analytic expression, not a single
number). Parameters (identical for both records):

| parameter | value |
|---|---|
| grid n (per direction) | 96 |
| steps | 400 |
| alpha | 1.0 |
| domain length L | 1.0 |
| amplitude A | 1.0 |
| diffusion number r = alpha*dt/h^2 | 0.1 |
| dtype | float64 |
| warm-up sweeps (excluded from timing) | 5 |
| repetitions | 3 (median reported) |

Pre-registered acceptance (fixed before the first run, in `spec.json`):
`max_rel_error_vs_analytic <= 3.0e-3` and `conservation_drift <= 1e-9`.

## 2. Method

- **Runner change** (`tensorbench/runner.py`): the `environment` block now
  records `device_type`, `device_model`, `device_count`, `device_memory_mb`,
  `device_probe`, `precision_mode` in addition to the existing fields (which
  are unchanged, so old result files stay readable). Probing is pure Python:
  platform/package info from the standard library; CUDA is probed in a
  try/except and any failure yields the string `"unknown"` — never a guess.
  Unit tests stub the probe functions (result data is never mocked).
- **Case** (`benchmarks/cases/stencil2d5pt/`): `spec.json` (pre-registered
  criteria, analytic reference expression), `stencil2d5pt_torch.py` (the
  workload; backend by parameter; CUDA timing bracketed by
  `torch.cuda.synchronize`; `backend_cuda` metric makes the device
  machine-checkable), and the two records.
- **CPU record**: produced on the 128-core host CPU of the build container
  (environment block: `device_type=cpu`, 128 cores, float64).
- **Accelerator record**: one job submitted to the platform compute lane on a
  single-GPU node (single data-center GPU, 40 GB), one GPU, timeout 600 s;
  the job ran once and finished in ~6 s of wall time. The probed
  `device_model` string contained a vendor model name and was generalized to
  `"a single data-center GPU (40 GB)"` before committing, as the site
  information rules require; `device_memory_mb` (40441) is kept because it is
  a measured quantity, not a name.
- **Time-to-solution** is the wall time of the *measured* sweeps only
  (warm-up excluded), i.e. the wall clock to reach the solution at the given
  accuracy. Peak-flops summation and device-utilization substitution are not
  used anywhere.

## 3. Results

### 3.1 Accuracy (both records, 3 repetitions, median)

| quantity | CPU | GPU | criterion | verdict |
|---|---|---|---|---|
| max_rel_error | 1.736503e-05 | 1.736503e-05 | <= 3.0e-3 | PASS (both) |
| l2_rel_error | 2.446278e-05 | 2.446278e-05 | — | — |
| conservation_drift | 3.494e-19 | 2.489e-18 | <= 1e-9 | PASS (both) |

The two `max_rel_error` values are identical to all reported digits
(1.73650289849724970e-05); no accumulation-order difference was observed between the
CPU and accelerator records, so there is nothing to disclose beyond this.

Reconciliation with the reference record (docs/EVALUATION_LOOP.md section 4,
`max_rel_error = 1.737e-05`): our value 1.736503e-05 differs by
-2.86e-04 relative — the reference is the same quantity rounded to
four significant figures.

### 3.2 Time-to-solution and throughput (median of 3)

| quantity | CPU | GPU | ratio |
|---|---|---|---|
| time-to-solution, sweep_seconds | 0.158499 s | 0.031845 s | 4.977x faster on GPU |
| throughput_mlups | 23.258 | 115.760 | 4.977x on GPU |
| step_seconds | 3.962e-04 | 7.961e-05 | — |
| subprocess wall_time (incl. startup + warm-up) | 6.500 s | 1.985 s | — |

Reproducibility (max relative deviation of the 3 sweep samples from their
median): CPU 1.411 %, GPU 1.166 % — both far below
the pre-declared 10 % bound, so the throughput ratio is reproducible.

### 3.3 Three-column ledger (accelerator job)

Definitions fixed before reading the numbers: the accelerator job consumed
`ratio x occupancy` of compute, expressed in CPU-equivalent time, where
`ratio` is the CPU/GPU time-to-solution ratio and `occupancy` is the GPU
subprocess wall time (the time the device was held); compute not spent on the
effective work (the CPU-equivalent time-to-solution) is waste.

| column | definition | value |
|---|---|---|
| utilization | effective work time / occupancy = 0.031845 / 1.984918 | 1.604 % |
| effective efficiency | CPU-equivalent effective work / occupancy = 0.158499 / 1.984918 | 7.985 % |
| wasted compute | ratio x occupancy - CPU time-to-solution = 4.977 x 1.984918 - 0.158499 | 9.721 s (CPU-equivalent) |

Total compute of the accelerator job: 9.879 s CPU-equivalent,
of which 0.158 s is effective work. The ledger shows the
expected small-workload pathology: the 4.98x speedup applies to
the 0.032 s of effective work, but the job held the GPU for
1.985 s, dominated by interpreter/torch startup and warm-up, so most
of the occupied device time was waste. The comparison is still valid because
both records use the same time-to-solution definition; the ledger just
quantifies the overhead.

## 4. Figure

`docs/research/figures/REPORT_W1-AG-09.png`: (a) time-to-solution,
(b) throughput, (c) max_rel_error of both records against the pre-registered
criterion and the reference value.

## 5. Caveats

- The CPU and GPU records were produced on different machines (128-core host
  CPU vs the single-GPU node); the comparison is at equal accuracy and equal
  workload, which is what the case is designed to measure, but it is not a
  same-machine A/B.
- The workload is small (0.032 s of effective GPU work); the
  three-column ledger is dominated by fixed startup overhead, so the
  utilization figure is a property of this workload size, not of the device.
- `device_memory_mb` is `"unknown"` in the CPU record (no probe for host
  memory was added; the field is device memory per the spec) and 40441 in the
  GPU record (measured).
- The GPU record's `implementation.revision` is `"unknown"` because the job
  ran from a staged copy outside a git checkout; the CPU record carries the
  checkout revision.
- Peak-flops and device-utilization numbers are deliberately absent: the
  comparison basis is time-to-solution at equal accuracy only.

## 6. Error verdict

| key quantity | value | baseline | error | < 3 % ? |
|---|---|---|---|---|
| max_rel_error (CPU) | 1.736503e-05 | analytic expression (pre-registered) | -0.0286 % vs the 1.737e-05 reference record | yes (and <= 3.0e-3 criterion, ~170x margin) |
| max_rel_error (GPU) | 1.736503e-05 | same analytic expression | identical to the CPU value to all reported digits | yes |
| conservation_drift (CPU / GPU) | 3.49e-19 / 2.49e-18 | 0 (periodic Laplacian annihilates constants) | float64 round-off level | yes (<= 1e-9) |
| throughput ratio reproducibility | CPU 1.411 % / GPU 1.166 % max deviation from median | pre-declared 10 % | within bound | yes |

Both records pass the pre-registered criteria; the same-accuracy condition
holds exactly (identical `max_rel_error`), and the wall-clock ratio is
4.98x (GPU faster) with a reproducible throughput ratio of
4.98x.
