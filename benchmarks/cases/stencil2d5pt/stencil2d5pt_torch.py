#!/usr/bin/env python3
"""Torch implementation of the 2-D five-point FTCS stencil benchmark.

Same discretisation as ``benchmarks/reference/stencil2d5pt/stencil2d5pt.py``
(periodic square, explicit five-point Laplacian, diffusion number r = 0.1,
float64), written once for torch so the CPU and accelerator records differ only
by the device the tensors live on. The backend is a parameter:

    --backend cpu    run on the host CPU
    --backend cuda   run on a CUDA device (fails loudly if none is usable)
    --backend auto   cuda when the runtime exposes one, otherwise cpu

The reported error is measured against the closed-form solution

    u(x, y, t) = A * exp(-2 * alpha * k^2 * t) * sin(k x) * sin(k y),  k = 2*pi/L,

and ``step_seconds`` is the wall time of the *measured* sweeps only (warm-up
sweeps are executed but excluded; on CUDA the timer is bracketed by
``torch.cuda.synchronize``). ``throughput_mlups`` is
``n * n * steps / sweep_seconds / 1e6``. ``backend_cuda`` is 1.0 when the run
actually used a CUDA device, 0.0 otherwise, so the device is machine-checkable
from the metrics file.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import torch

BACKENDS = ("cpu", "cuda", "auto")
DTYPES = {"float32": torch.float32, "float64": torch.float64}


def _resolve_backend(requested: str) -> str:
    if requested == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if requested == "cuda" and not torch.cuda.is_available():
        raise SystemExit("backend=cuda requested but torch.cuda.is_available() is False")
    return requested


def _initial_field(n: int, length: float, amplitude: float, dtype, device) -> torch.Tensor:
    h = length / n
    coords = torch.arange(n, dtype=dtype, device=device) * h
    k = 2.0 * math.pi / length
    gx, gy = torch.meshgrid(coords, coords, indexing="ij")
    return amplitude * torch.sin(k * gx) * torch.sin(k * gy)


def _sweep(u: torch.Tensor, r: float) -> torch.Tensor:
    """One explicit five-point FTCS sweep on a periodic grid."""
    laplacian = (
        torch.roll(u, 1, dims=0)
        + torch.roll(u, -1, dims=0)
        + torch.roll(u, 1, dims=1)
        + torch.roll(u, -1, dims=1)
        - 4.0 * u
    )
    return u + r * laplacian


def _advance(u: torch.Tensor, r: float, sweeps: int) -> torch.Tensor:
    for _ in range(sweeps):
        u = _sweep(u, r)
    return u


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backend", choices=BACKENDS, default="auto")
    parser.add_argument("--n", type=int, default=96, help="cells per direction")
    parser.add_argument("--steps", type=int, default=400)
    parser.add_argument("--alpha", type=float, default=1.0, help="diffusivity")
    parser.add_argument("--length", type=float, default=1.0, help="periodic domain length")
    parser.add_argument("--amplitude", type=float, default=1.0)
    parser.add_argument("--warmup-sweeps", type=int, default=5,
                        help="sweeps executed but excluded from the timed measurement")
    parser.add_argument("--dtype", choices=sorted(DTYPES), default="float64")
    parser.add_argument("--threads", type=int, default=0,
                        help="torch intra-op thread count (0 = leave default)")
    parser.add_argument("--out", required=True, help="metrics JSON path")
    args = parser.parse_args(argv)

    if args.n < 4 or args.steps < 1 or args.warmup_sweeps < 0:
        parser.error("--n must be >= 4, --steps >= 1, --warmup-sweeps >= 0")

    if args.threads > 0:
        torch.set_num_threads(args.threads)

    backend = _resolve_backend(args.backend)
    device = torch.device(backend)
    dtype = DTYPES[args.dtype]
    used_cuda = device.type == "cuda"

    h = args.length / args.n
    dt = 0.1 * h * h / args.alpha
    r = args.alpha * dt / (h * h)
    total_time = dt * args.steps
    k = 2.0 * math.pi / args.length
    decay = math.exp(-2.0 * args.alpha * k * k * total_time)

    u0 = _initial_field(args.n, args.length, args.amplitude, dtype, device)
    mean_initial = float(u0.mean().item())

    # Warm-up sweeps are executed on a throw-away copy (so allocator / kernel
    # caches are warm) but are excluded from both the timed region and the
    # field compared against the closed-form solution: the measured field must
    # be the state after exactly ``steps`` sweeps from t = 0.
    if args.warmup_sweeps:
        _advance(u0.clone(), r, args.warmup_sweeps)
    if used_cuda:
        torch.cuda.synchronize(device)
    started = time.perf_counter()
    u = _advance(u0.clone(), r, args.steps)
    if used_cuda:
        torch.cuda.synchronize(device)
    sweep_seconds = time.perf_counter() - started

    coords = torch.arange(args.n, dtype=dtype, device=device) * h
    gx, gy = torch.meshgrid(coords, coords, indexing="ij")
    exact = args.amplitude * decay * torch.sin(k * gx) * torch.sin(k * gy)
    err = (u - exact).abs()
    max_rel_error = float(err.max().item()) / args.amplitude
    l2_rel_error = float(torch.sqrt((err * err).sum()).item()
                         / torch.sqrt((exact * exact).sum()).item())
    mean_final = float(u.mean().item())
    conservation_drift = abs(mean_final - mean_initial)

    updated_cells = float(args.n) * args.n * args.steps
    metrics = {
        "max_rel_error": max_rel_error,
        "l2_rel_error": l2_rel_error,
        "conservation_drift": conservation_drift,
        "throughput_mlups": updated_cells / sweep_seconds / 1e6 if sweep_seconds > 0 else 0.0,
        "step_seconds": sweep_seconds / args.steps,
        "sweep_seconds": sweep_seconds,
        "field_sum": float(u.sum().item()),
        "diffusion_number": r,
        "total_time": total_time,
        "backend_cuda": 1.0 if used_cuda else 0.0,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"metrics": metrics}, indent=2) + "\n", encoding="utf-8")
    print(
        f"backend={backend} dtype={args.dtype} n={args.n} steps={args.steps} "
        f"max_rel_error={max_rel_error:.6e} sweep_seconds={sweep_seconds:.6f} "
        f"throughput_mlups={metrics['throughput_mlups']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
