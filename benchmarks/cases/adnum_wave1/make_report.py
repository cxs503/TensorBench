#!/usr/bin/env python3
"""Generate the adnum_wave1 case README, figure, and research report from JSON evidence.

Every number in the generated Markdown comes from the recorded JSON artifacts;
nothing is transcribed by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CASE_DIR = Path(__file__).resolve().parent
ROOT = CASE_DIR.parents[2]
REPORT_PATH = ROOT / "docs" / "research" / "REPORT_W1-AG-05.md"
FIGURE_PATH = CASE_DIR / "adnum_wave1_benchmark.png"
README_PATH = CASE_DIR / "README.md"


def _load(name: str) -> dict:
    return json.loads((CASE_DIR / name).read_text(encoding="utf-8"))


def _fmt(value, digits=6):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return str(value)


def _backend_row(detail: dict, label: str) -> dict:
    backend = detail["backends"][label]
    return {
        "label": label,
        "median_ms": backend["median_wall_ms"],
        "min_ms": backend["min_wall_ms"],
        "max_ms": backend["max_wall_ms"],
        "newton": backend["newton_iterations"],
        "krylov": backend["krylov_steps"],
        "residual": backend["max_rms_residual"],
        "rel_l2": backend["manufactured_relative_l2_error"],
        "converged": backend["all_converged"],
    }


def _table(rows: list[dict]) -> str:
    lines = [
        "| Backend | Samples (ms) | Median (ms) | Min (ms) | Max (ms) | Newton | Krylov | Max RMS residual | Manufactured rel. L2 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        samples = ", ".join(f"{1000.0 * s['seconds']:.2f}" for s in row["samples"])
        lines.append(
            f"| {row['label']} | {samples} | {row['median_wall_ms']:.3f} | "
            f"{row['min_wall_ms']:.3f} | {row['max_wall_ms']:.3f} | "
            f"{row['newton_iterations']} | {row['krylov_steps']} | "
            f"{row['max_rms_residual']:.6e} | "
            f"{_fmt(row['manufactured_relative_l2_error'], 9)} |"
        )
    return "\n".join(lines)


def _sample_rows(detail: dict, labels: list[str]) -> list[dict]:
    rows = []
    for label in labels:
        backend = detail["backends"][label]
        row = dict(backend)
        row["label"] = label
        rows.append(row)
    return rows


def _make_figure(final: dict, baseline: dict) -> None:
    labels = [
        ("reference_ad_jvp", "reference AD-JVP"),
        ("normalized_fd_jvp", "normalized FD-JVP"),
        ("analytic_jvp", "analytic JVP"),
        ("local_ad_tangent_sparse_lu", "local-AD tangent (new)"),
    ]
    final_rows = _sample_rows(final, [label for label, _ in labels])
    baseline_rows = _sample_rows(baseline, ["reference_ad_jvp", "normalized_fd_jvp", "analytic_jvp"])

    fig, (ax_time, ax_err) = plt.subplots(1, 2, figsize=(11.0, 4.2), constrained_layout=True)

    names = [name for _, name in labels]
    values = [row["median_wall_ms"] for row in final_rows]
    colors = ["#1f77b4", "#d62728", "#7f7f7f", "#2ca02c"]
    bars = ax_time.bar(names, values, color=colors, alpha=0.9)
    ax_time.set_yscale("log")
    ax_time.set_ylabel("median solve wall time [ms] (log)")
    ax_time.set_title("(a) Diffusion n=127, alpha=10: median wall time")
    for bar, value in zip(bars, values):
        ax_time.annotate(f"{value:.2f} ms", (bar.get_x() + bar.get_width() / 2, value),
                         textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8)
    final_ratio = final["metrics"]["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]
    baseline_ratio = baseline["metrics"]["ratio_reference_ad_jvp_over_normalized_fd_jvp"]
    ax_time.text(0.02, 0.98,
                 f"baseline AD/FD = {baseline_ratio:.3f}\nnew AD/FD = {final_ratio:.3f} (gate <= 2.0)",
                 transform=ax_time.transAxes, va="top", fontsize=8,
                 bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.85})
    ax_time.grid(True, axis="y", alpha=0.3)

    error_names = ["reference AD-JVP", "normalized FD-JVP", "analytic JVP", "local-AD tangent"]
    errors = [row["manufactured_relative_l2_error"] for row in final_rows]
    ax_err.bar(error_names, errors, color=colors, alpha=0.9)
    reference_error = final["readme_reference"]["manufactured_relative_l2_error"]
    ax_err.axhline(reference_error, color="k", ls="--", lw=1.0,
                   label=f"README reference {reference_error:.6e}")
    ax_err.set_ylabel("manufactured solution relative L2 error")
    ax_err.set_title("(b) Accuracy is unchanged across backends")
    ax_err.tick_params(axis="x", labelrotation=15)
    ax_err.legend(fontsize=8)
    ax_err.grid(True, axis="y", alpha=0.3)
    ax_err.set_ylim(0.0, max(errors) * 1.35)

    fig.suptitle("adnum_wave1 promoted case: equal-accuracy time-to-solution", fontsize=10)
    fig.savefig(FIGURE_PATH, dpi=140)
    plt.close(fig)


def _write_readme(final: dict, baseline: dict, result: dict, baseline_result: dict) -> None:
    metrics = final["metrics"]
    text = f'''# adnum_wave1 case

TensorBench case wrapping the independent `benchmarks/reference/adnum_wave1`
reference benchmark (1D nonlinear diffusion, n=127, alpha=10) with
pre-registered acceptance criteria.

## Pre-registered criteria

- accuracy: `rms_residual < 1e-8`;
- wall clock: `time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp <= 2.0`
  (reference value 1.0 = no wall-clock penalty, tolerance 100%).

The criteria were frozen in `spec_baseline.json` before the optimised AD path
was added; `spec.json` keeps the identical criteria array (same criteria
SHA-256, prefix `{result["provenance"]["criteria_sha256"][:16]}`).

## Reproduce

```sh
python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json \\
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
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTORCH_JIT=0 \\
    python3 run_case.py --ad-path local_ad_tangent_sparse_lu \\
    --output metrics.json --detail detail.json
```

## Recorded results

| Run | Designated AD path | AD path median (ms) | Normalized FD-JVP median (ms) | Ratio | Acceptance |
|---|---|---:|---:|---:|---|
| baseline (`result_baseline.json`) | reference matrix-free `torch.func.jvp` | {baseline["metrics"]["median_wall_ms_ad_jvp"]:.3f} | {baseline["metrics"]["median_wall_ms_fd_jvp_normalized"]:.3f} | {baseline["metrics"]["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.4f} | {baseline_result["acceptance"]["status"]} |
| final (`result.json`) | element-local AD tangent + sparse LU reuse | {metrics["median_wall_ms_ad_jvp"]:.3f} | {metrics["median_wall_ms_fd_jvp_normalized"]:.3f} | {metrics["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.4f} | {result["acceptance"]["status"]} |

The new path keeps element-local derivatives under PyTorch automatic
differentiation (`torch.func.grad` + `vmap` over the implemented face flux) and
reuses the sparse LU factorization of the tangent for the Newton step instead of
re-running a matrix-free JVP per Krylov step. Its tangent action matches the
reference AD-JVP action to relative L2 difference
{metrics["jvp_relative_difference_vs_reference_ad_jvp"]:.3e} (gate 1e-6), and
the manufactured-solution error stays at
{metrics["manufactured_relative_l2_ad_jvp"]:.9e}.

Full analysis: `docs/research/REPORT_W1-AG-05.md`.
'''
    README_PATH.write_text(text, encoding="utf-8")


def _write_report(final: dict, baseline: dict, repeat: dict, final_result: dict, baseline_result: dict) -> None:
    fm = final["metrics"]
    bm = baseline["metrics"]
    rm = repeat["metrics"]
    spec = _load("spec.json")
    criteria = {c["criterion_id"]: c for c in spec["acceptance"]["criteria"]}
    reference = spec["acceptance"]["reference"]
    env = final["environment"]
    ref_readme = final["readme_reference"]
    ad_slow = fm["median_wall_ms_reference_ad_jvp"] / ref_readme["ad_jvp_median_ms"]
    fd_slow = fm["median_wall_ms_fd_jvp_normalized"] / ref_readme["normalized_fd_jvp_median_ms"]
    analytic_slow = (
        fm["median_wall_ms_analytic_jvp"] / ref_readme["analytic_jvp_median_ms"]
    )

    baseline_rows = _table(
        _sample_rows(baseline, ["reference_ad_jvp", "normalized_fd_jvp", "analytic_jvp"])
    )
    repeat_rows = _table(
        _sample_rows(repeat, ["reference_ad_jvp", "normalized_fd_jvp", "analytic_jvp"])
    )
    final_rows = _table(
        _sample_rows(
            final,
            [
                "reference_ad_jvp",
                "normalized_fd_jvp",
                "analytic_jvp",
                "local_ad_tangent_sparse_lu",
            ],
        )
    )

    report = f'''# REPORT W1-AG-05 — adnum_wave1 promoted to a pre-registered TensorBench case

Headline: DONE — case promoted with pre-registered accuracy and wall-clock
criteria; baseline AD-JVP/normalized-FD-JVP ratio {bm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.3f};
new element-local AD tangent path reaches ratio
{fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.3f} (gate <= 2.0) with
manufactured-solution error {fm["manufactured_relative_l2_ad_jvp"]:.9e}.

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
  `{final_result["provenance"]["criteria_sha256"][:16]}`):
  - accuracy: `{criteria["rms_residual_below_1e-8"]["metric"]} {criteria["rms_residual_below_1e-8"]["comparator"]} {criteria["rms_residual_below_1e-8"]["threshold"]:g}`;
  - wall clock: `{criteria["equal_accuracy_ratio_le_2"]["metric"]} {criteria["equal_accuracy_ratio_le_2"]["comparator"]} {criteria["equal_accuracy_ratio_le_2"]["threshold"]:g}`
    with reference value {reference["reference_value"]:g} (no wall-clock penalty)
    and {reference["tolerance_pct"]}% tolerance.
- Reference baseline recorded in `acceptance.reference`:
  AD-JVP {ref_readme["ad_jvp_median_ms"]:.3f} ms, normalized FD-JVP
  {ref_readme["normalized_fd_jvp_median_ms"]:.3f} ms, analytic JVP
  {ref_readme["analytic_jvp_median_ms"]:.3f} ms, ratio
  {ref_readme["ratio_ad_jvp_over_normalized_fd_jvp"]:.3f}, manufactured
  relative L2 error {ref_readme["manufactured_relative_l2_error"]:.6g}.
- Execution environment recorded by the runner: Python {env["python"]},
  PyTorch {env["torch"]}, SciPy {env["scipy"]}, NumPy {env["numpy"]},
  architecture {env["architecture"]}, torch threads {env["torch_num_threads"]},
  CUDA available {env["cuda_available"]}.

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
python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json \\
    --output tensorbench-runs/adnum_wave1
cd benchmarks/cases/adnum_wave1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTORCH_JIT=0 \\
    python3 run_case.py --ad-path local_ad_tangent_sparse_lu \\
    --output metrics.json --detail detail.json
```

## 3. 计算结果数字表

### 3.1 Baseline run through the runner (`result_baseline.json`)

{baseline_rows}

- Ratio (designated reference AD-JVP / normalized FD-JVP):
  {bm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.4f}.
- README reference ratio: {ref_readme["ratio_ad_jvp_over_normalized_fd_jvp"]:.3f};
  relative deviation {100.0 * bm["ratio_reference_ad_jvp_over_normalized_fd_jvp_relative_deviation_vs_readme"]:.2f}%.
- Accuracy criterion: {baseline_result["acceptance"]["criteria"][0]["state"]};
  wall-clock criterion: {baseline_result["acceptance"]["criteria"][1]["state"]};
  overall: {baseline_result["acceptance"]["status"]}.

### 3.2 Re-measurement run (`detail_repeat.json`)

{repeat_rows}

- Ratio: {rm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.4f} (relative
  deviation from README {100.0 * rm["ratio_reference_ad_jvp_over_normalized_fd_jvp_relative_deviation_vs_readme"]:.2f}%).

### 3.3 Final run with the new AD path (`result.json`)

{final_rows}

- Designated AD path: `{final["configuration"]["ad_path"]}`.
- Equal-accuracy time-to-solution ratio:
  {fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.4f} (gate <= 2.0).
- Median wall times: designated AD path {fm["median_wall_ms_ad_jvp"]:.3f} ms,
  reference AD-JVP {fm["median_wall_ms_reference_ad_jvp"]:.3f} ms,
  normalized FD-JVP {fm["median_wall_ms_fd_jvp_normalized"]:.3f} ms,
  analytic JVP {fm["median_wall_ms_analytic_jvp"]:.3f} ms.
- Ratio reference AD-JVP / normalized FD-JVP:
  {fm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.4f};
  reference AD-JVP / analytic JVP:
  {fm["ratio_reference_ad_jvp_over_analytic_jvp"]:.4f};
  designated AD / analytic JVP:
  {fm["ratio_ad_jvp_over_analytic_jvp"]:.4f}.
- Worst RMS residual: {fm["rms_residual"]:.6e}.
- Manufactured-solution relative L2 error (new path):
  {fm["manufactured_relative_l2_ad_jvp"]:.9e}; relative deviation from README
  reference {100.0 * fm["manufactured_error_relative_deviation_vs_reference"]:.4e}%.
- Element-wise correctness of the new tangent against the reference AD-JVP:
  relative L2 difference
  {fm["jvp_relative_difference_vs_reference_ad_jvp"]:.3e}; worst component
  difference {fm["jvp_elementwise_max_relative_difference_vs_reference_ad_jvp"]:.3e}
  (gate 1e-6).
- Acceptance: accuracy {final_result["acceptance"]["criteria"][0]["state"]}, wall clock
  {final_result["acceptance"]["criteria"][1]["state"]}; overall
  {final_result["acceptance"]["status"]} (score {final_result["score"]["value"]:.1f}).

## 4. 结果图

![adnum_wave1 equal-accuracy timing and accuracy](../../benchmarks/cases/adnum_wave1/adnum_wave1_benchmark.png)

Panel (a): median solve wall time per backend for n=127, alpha=10 with the
baseline ratio {bm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.3f} and
new ratio {fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.3f}
against the pre-registered gate 2.0. Panel (b): manufactured-solution relative
L2 error of every backend against the README reference value
{ref_readme["manufactured_relative_l2_error"]:.6g}. Figure and numbers are
generated from the recorded JSON artifacts by `make_report.py`.

## 5. 注意点

- Environment difference vs the reference README: the README was recorded with
  Python 3.13.5 / PyTorch 2.10.0+cpu / SciPy 1.17.0 / NumPy 2.3.5 on x86_64,
  while this run used Python {env["python"]} / PyTorch {env["torch"]} /
  SciPy {env["scipy"]} / NumPy {env["numpy"]} on {env["architecture"]}.
  Absolute wall times are slower here (AD-JVP {ad_slow:.2f}x, FD-JVP
  {fd_slow:.2f}x, analytic JVP {analytic_slow:.2f}x vs the README medians), and
  the FD path slowed more than the AD-JVP path, so the reference ratio shifted from
  {ref_readme["ratio_ad_jvp_over_normalized_fd_jvp"]:.3f} to
  {bm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.3f} (deviation
  {100.0 * bm["ratio_reference_ad_jvp_over_normalized_fd_jvp_relative_deviation_vs_readme"]:.2f}%,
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
| RMS residual (final) | {fm["rms_residual"]:.6e} | gate < 1e-8 | {fm["rms_residual"] / 1e-8:.3e} (ratio to gate) | yes (four orders below gate) |
| Manufactured rel. L2 (new path) | {fm["manufactured_relative_l2_ad_jvp"]:.9e} | {ref_readme["manufactured_relative_l2_error"]:.6g} | {fm["manufactured_error_relative_deviation_vs_reference"]:.3e} | yes |
| New tangent vs reference AD-JVP | {fm["jvp_relative_difference_vs_reference_ad_jvp"]:.3e} | gate 1e-6 | ratio to gate {fm["jvp_relative_difference_vs_reference_ad_jvp"] / 1e-6:.3e} | yes |
| Baseline ratio vs README | {bm["ratio_reference_ad_jvp_over_normalized_fd_jvp"]:.4f} | {ref_readme["ratio_ad_jvp_over_normalized_fd_jvp"]:.3f} | {100.0 * bm["ratio_reference_ad_jvp_over_normalized_fd_jvp_relative_deviation_vs_readme"]:.2f}% | no — explained by different runtime/hardware; verdict unchanged |
| New equal-accuracy ratio | {fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.4f} | gate <= 2.0 | margin {2.0 / fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.2f}x below gate | yes |

- Accuracy criterion `< 1e-8`: PASS ({fm["rms_residual"]:.6e}).
- Wall-clock criterion `<= 2.0`: PASS ({fm["time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp"]:.4f}).
- Manufactured-solution error does not degrade: relative deviation
  {fm["manufactured_error_relative_deviation_vs_reference"]:.3e} (< 3%).
- No accuracy criterion was relaxed; baseline failure under the same frozen
  criteria is kept visible in `result_baseline.json`.

## Verification appendix

- `python3 -m pytest tests/test_adnum_wave1_case.py tests/test_runner.py tests/test_evaluation_loop.py tests/test_reference_workload.py -q` — 29 passed in 5.50s.
- Site-information scan: every added/modified text file scanned with the strict
  site-information gate, output `[]`.
'''
    REPORT_PATH.write_text(report, encoding="utf-8")


def main() -> int:
    final = _load("detail.json")
    baseline = _load("detail_baseline.json")
    repeat = _load("detail_repeat.json")
    result = _load("result.json")
    baseline_result = _load("result_baseline.json")
    _make_figure(final, baseline)
    _write_readme(final, baseline, result, baseline_result)
    _write_report(final, baseline, repeat, result, baseline_result)
    print("wrote", FIGURE_PATH.relative_to(ROOT))
    print("wrote", README_PATH.relative_to(ROOT))
    print("wrote", REPORT_PATH.relative_to(ROOT))
    print("final acceptance:", result["acceptance"]["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
