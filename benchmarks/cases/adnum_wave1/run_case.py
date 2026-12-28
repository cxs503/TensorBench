#!/usr/bin/env python3
"""TensorBench workload for the adnum_wave1 diffusion case (n=127, alpha=10).

The workload imports the reference benchmark functions directly (no copied
solver logic), times each derivative backend with one warm-up and five repeats
in the same process, verifies the local-AD tangent against the reference
forward-mode AD action, and writes a flat metrics file for the runner plus a
detailed evidence file with every sample.

Run through the runner:
  python3 -m tensorbench run --spec benchmarks/cases/adnum_wave1/spec.json \
      --output tensorbench-runs/adnum_wave1
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
import torch

CASE_DIR = Path(__file__).resolve().parent
REFERENCE_DIR = CASE_DIR.parents[1] / "reference" / "adnum_wave1"
for path in (str(REFERENCE_DIR), str(CASE_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

import benchmark as reference_benchmark  # noqa: E402
import sensitivity as reference_sensitivity  # noqa: E402

PROBLEM = "diffusion"
N = 127
ALPHA = 10.0
FD_STEP_H = 1e-5
WARMUP = 1
REPEATS = 5

README_REFERENCE = {
    "source": "benchmarks/reference/adnum_wave1/README.md#Measured results (diffusion n=127 alpha=10)",
    "ad_jvp_median_ms": 81.053,
    "normalized_fd_jvp_median_ms": 15.418,
    "analytic_jvp_median_ms": 8.331,
    "ratio_ad_jvp_over_normalized_fd_jvp": 5.257,
    "ratio_ad_jvp_over_analytic_jvp": 9.729,
    "manufactured_relative_l2_error": 7.36306e-05,
}

AD_PATH_CHOICES = ("reference_ad_jvp", "local_ad_tangent_sparse_lu")


def _brief(result: dict) -> dict:
    brief = {
        "converged": bool(result.get("converged", False)),
        "residual": float(result["residual"]),
        "iterations": int(result.get("iterations", 0)),
        "seconds": float(result["seconds"]),
    }
    for key in ("krylov", "backtracks", "factorizations", "linear_solves"):
        if key in result:
            brief[key] = int(result[key])
    if "residual_mismatch_vs_reference" in result:
        brief["residual_mismatch_vs_reference"] = float(result["residual_mismatch_vs_reference"])
    relative_l2 = result.get("relative_l2")
    brief["relative_l2"] = None if relative_l2 is None else float(relative_l2)
    history = result.get("history")
    if history is not None:
        brief["residual_history"] = [float(x) for x in history]
    return brief


def _measure(label: str, fn) -> dict:
    warmup = _brief(fn())
    samples = [_brief(fn()) for _ in range(REPEATS)]
    seconds = [sample["seconds"] for sample in samples]
    residuals = [sample["residual"] for sample in samples]
    errors = [
        sample["relative_l2"] for sample in samples if sample["relative_l2"] is not None
    ]
    return {
        "label": label,
        "warmup": warmup,
        "samples": samples,
        "median_wall_ms": 1000.0 * float(np.median(seconds)),
        "min_wall_ms": 1000.0 * float(min(seconds)),
        "max_wall_ms": 1000.0 * float(max(seconds)),
        "max_rms_residual": float(max(residuals)),
        "all_converged": all(sample["converged"] for sample in samples),
        "manufactured_relative_l2_error": float(errors[-1]) if errors else None,
        "newton_iterations": int(samples[-1]["iterations"]),
        "krylov_steps": int(samples[-1].get("krylov", 0)),
    }


def _problem_components():
    residual_reference, jacobian_reference, _, _, truth = reference_benchmark.problem(
        N, ALPHA, PROBLEM
    )
    return residual_reference, jacobian_reference, truth


def _local_ad_jvp_verification(residual_reference, n: int, alpha: float, h: float) -> dict:
    import ad_local_jvp

    probe_state = torch.linspace(-1.0, 1.0, n, dtype=torch.float64) * 0.3
    tangent = ad_local_jvp.assemble_local_ad_tangent(probe_state, alpha, h)
    index = torch.arange(n, dtype=torch.float64)
    seeds = [
        torch.cos(index),
        torch.linspace(-1.0, 1.0, n, dtype=torch.float64),
        torch.ones(n, dtype=torch.float64),
    ]
    worst_relative = 0.0
    worst_component = 0.0
    per_seed = []
    for seed in seeds:
        reference = torch.func.jvp(residual_reference, (probe_state,), (seed,))[1].numpy()
        candidate = tangent @ seed.numpy()
        scale = float(np.linalg.norm(reference))
        relative = float(np.linalg.norm(candidate - reference) / scale)
        component = float(np.max(np.abs(candidate - reference)) / scale)
        per_seed.append(
            {"relative_l2": relative, "max_component_over_l2": component}
        )
        worst_relative = max(worst_relative, relative)
        worst_component = max(worst_component, component)
    return {
        "probe_state": "0.3 * linspace(-1, 1, n)",
        "probe_vectors": 3,
        "per_seed": per_seed,
        "max_jvp_relative_difference": worst_relative,
        "max_jvp_component_difference": worst_component,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--ad-path",
        choices=AD_PATH_CHOICES,
        default="reference_ad_jvp",
        help="Designated AD backend used for the equal-accuracy ratio metric.",
    )
    parser.add_argument("--output", required=True, help="Flat metrics JSON path.")
    parser.add_argument("--detail", required=True, help="Detailed evidence JSON path.")
    return parser


def main(argv=None) -> int:
    args = build_arg_parser().parse_args(argv)
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)

    residual_reference, jacobian_reference, truth = _problem_components()

    backends: dict[str, dict] = {}
    backends["reference_ad_jvp"] = _measure(
        "reference_ad_jvp",
        lambda: reference_benchmark.solve(N, ALPHA, PROBLEM, "ad_jvp"),
    )
    backends["normalized_fd_jvp"] = _measure(
        "normalized_fd_jvp",
        lambda: reference_sensitivity.solve(N, ALPHA, FD_STEP_H),
    )
    backends["analytic_jvp"] = _measure(
        "analytic_jvp",
        lambda: reference_benchmark.solve(N, ALPHA, PROBLEM, "analytic_jvp"),
    )

    jvp_verification = None
    if args.ad_path == "local_ad_tangent_sparse_lu":
        import ad_local_jvp

        h = 1.0 / (N + 1)
        jvp_verification = _local_ad_jvp_verification(residual_reference, N, ALPHA, h)
        backends["local_ad_tangent_sparse_lu"] = _measure(
            "local_ad_tangent_sparse_lu",
            lambda: ad_local_jvp.solve_local_ad(
                N, ALPHA, residual_reference, truth, rms_tol=1e-8, max_outer=150
            ),
        )

    designated = backends[args.ad_path]
    fd_backend = backends["normalized_fd_jvp"]
    reference_ad = backends["reference_ad_jvp"]
    analytic = backends["analytic_jvp"]

    ratio_designated = designated["median_wall_ms"] / fd_backend["median_wall_ms"]
    ratio_reference = reference_ad["median_wall_ms"] / fd_backend["median_wall_ms"]
    ratio_reference_analytic = reference_ad["median_wall_ms"] / analytic["median_wall_ms"]
    ratio_designated_analytic = designated["median_wall_ms"] / analytic["median_wall_ms"]

    all_residuals = [
        backend["max_rms_residual"] for backend in backends.values()
    ] + [backend["warmup"]["residual"] for backend in backends.values()]

    metrics: dict[str, float] = {
        "rms_residual": float(max(all_residuals)),
        "time_to_solution_ratio_ad_jvp_over_normalized_fd_jvp": float(ratio_designated),
        "median_wall_ms_ad_jvp": float(designated["median_wall_ms"]),
        "median_wall_ms_reference_ad_jvp": float(reference_ad["median_wall_ms"]),
        "median_wall_ms_fd_jvp_normalized": float(fd_backend["median_wall_ms"]),
        "median_wall_ms_analytic_jvp": float(analytic["median_wall_ms"]),
        "ratio_reference_ad_jvp_over_normalized_fd_jvp": float(ratio_reference),
        "ratio_reference_ad_jvp_over_normalized_fd_jvp_relative_deviation_vs_readme": float(
            abs(ratio_reference - README_REFERENCE["ratio_ad_jvp_over_normalized_fd_jvp"])
            / README_REFERENCE["ratio_ad_jvp_over_normalized_fd_jvp"]
        ),
        "ratio_reference_ad_jvp_over_analytic_jvp": float(ratio_reference_analytic),
        "ratio_ad_jvp_over_analytic_jvp": float(ratio_designated_analytic),
        "newton_iterations_ad_jvp": float(designated["newton_iterations"]),
        "krylov_steps_fd_jvp_normalized": float(fd_backend["krylov_steps"]),
    }
    for key, backend in (
        ("ad_jvp", designated),
        ("reference_ad_jvp", reference_ad),
        ("fd_jvp_normalized", fd_backend),
        ("analytic_jvp", analytic),
    ):
        value = backend["manufactured_relative_l2_error"]
        if value is not None:
            metrics[f"manufactured_relative_l2_{key}"] = float(value)
    designated_error = designated["manufactured_relative_l2_error"]
    if designated_error is not None:
        reference_error = README_REFERENCE["manufactured_relative_l2_error"]
        metrics["manufactured_error_relative_deviation_vs_reference"] = float(
            abs(designated_error - reference_error) / reference_error
        )
    if "local_ad_tangent_sparse_lu" in backends:
        metrics["median_wall_ms_ad_local_tangent_sparse_lu"] = float(
            backends["local_ad_tangent_sparse_lu"]["median_wall_ms"]
        )
    if jvp_verification is not None:
        metrics["jvp_relative_difference_vs_reference_ad_jvp"] = float(
            jvp_verification["max_jvp_relative_difference"]
        )
        metrics["jvp_elementwise_max_relative_difference_vs_reference_ad_jvp"] = float(
            jvp_verification["max_jvp_component_difference"]
        )

    detail = {
        "schema": "adnum_wave1_case/1",
        "configuration": {
            "problem": PROBLEM,
            "n": N,
            "alpha": ALPHA,
            "fd_step_h": FD_STEP_H,
            "warmup": WARMUP,
            "measured_repeats": REPEATS,
            "aggregation": "median",
            "threads": int(torch.get_num_threads()),
            "dtype": "float64",
            "ad_path": args.ad_path,
        },
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "scipy": scipy.__version__,
            "numpy": np.__version__,
            "architecture": platform.machine(),
            "torch_num_threads": int(torch.get_num_threads()),
            "cuda_available": bool(torch.cuda.is_available()),
        },
        "readme_reference": README_REFERENCE,
        "backends": backends,
        "jvp_verification": jvp_verification,
        "metrics": metrics,
    }

    Path(args.output).write_text(
        json.dumps(metrics, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    Path(args.detail).write_text(
        json.dumps(detail, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "ad_path": args.ad_path,
                "ratio_designated": round(ratio_designated, 4),
                "ratio_reference_ad_jvp_over_fd": round(ratio_reference, 4),
                "median_wall_ms": {
                    "designated": round(designated["median_wall_ms"], 3),
                    "reference_ad_jvp": round(reference_ad["median_wall_ms"], 3),
                    "normalized_fd_jvp": round(fd_backend["median_wall_ms"], 3),
                    "analytic_jvp": round(analytic["median_wall_ms"], 3),
                },
                "rms_residual": metrics["rms_residual"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
