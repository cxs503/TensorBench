"""Low-overhead automatic-differentiation tangent path for adnum_wave1 diffusion.

The reference matrix-free AD-JVP backend calls ``torch.func.jvp`` on the whole
residual once per Krylov matvec.  This module keeps the derivative itself
automatic: element-local face-flux derivatives are obtained from PyTorch
automatic differentiation (``torch.func.grad`` + ``vmap``) of the actually
implemented element flux.  The assembled tridiagonal tangent is factorized once
per outer Newton iteration and the factorization is reused to solve the tangent
equation instead of rebuilding a matrix-free JVP for every Krylov step.

No reference-benchmark file is modified; the source term is recovered from the
reference residual at the zero state so the problem definition is not copied.
"""
from __future__ import annotations

import math
import time

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu
import torch
from torch.func import grad, vmap

torch.set_default_dtype(torch.float64)


def face_flux(left, right, alpha):
    """Conservative centered face flux on one element (differentiable)."""
    delta = right - left
    mean = (left + right) / 2.0
    return delta * (1.0 + alpha * mean * mean)


_DF_DLEFT = vmap(grad(face_flux, argnums=0), in_dims=(0, 0, None))
_DF_DRIGHT = vmap(grad(face_flux, argnums=1), in_dims=(0, 0, None))


def residual_local(u, alpha, h, source):
    """Residual assembled from the same element-local flux that AD differentiates."""
    u = torch.as_tensor(u, dtype=torch.float64)
    padded = torch.cat((u.new_zeros(1), u, u.new_zeros(1)))
    flux = face_flux(padded[:-1], padded[1:], float(alpha))
    return (flux[:-1] - flux[1:]) / (h ** 2) - source


def assemble_local_ad_tangent(u, alpha, h):
    """Assemble the tridiagonal tangent matrix from element-local AD derivatives."""
    u = torch.as_tensor(u, dtype=torch.float64)
    padded = torch.cat((u.new_zeros(1), u, u.new_zeros(1)))
    left, right = padded[:-1], padded[1:]
    d_left = _DF_DLEFT(left, right, float(alpha)).numpy() / (h ** 2)
    d_right = _DF_DRIGHT(left, right, float(alpha)).numpy() / (h ** 2)
    lower = d_left[1:-1]
    diagonal = d_right[:-1] - d_left[1:]
    upper = -d_right[1:-1]
    return sp.diags([lower, diagonal, upper], [-1, 0, 1], format="csc")


def solve_local_ad(
    n: int,
    alpha: float,
    residual_reference,
    truth,
    *,
    rms_tol: float = 1e-8,
    max_outer: int = 150,
    max_backtracks: int = 25,
) -> dict:
    """Newton solve using the local-AD tangent and sparse LU factorization reuse.

    ``residual_reference`` is used only to recover the source term at the zero
    state (problem setup, outside the timed region) and to supply the reference
    manufactured solution error comparison.
    """
    h = 1.0 / (n + 1)
    zero = torch.zeros(n, dtype=torch.float64)
    source = -residual_reference(zero)
    # The AD-differentiated residual must agree with the reference residual.
    probe = torch.linspace(-1.0, 1.0, n, dtype=torch.float64) * 0.3
    residual_mismatch = float(
        torch.max(torch.abs(residual_local(probe, alpha, h, source) - residual_reference(probe)))
    )

    u = torch.zeros(n, dtype=torch.float64)
    history: list[float] = []
    factorizations = 0
    linear_solves = 0
    backtracks = 0
    residual_calls = 0
    converged = False
    t0 = time.perf_counter()
    for outer in range(max_outer + 1):
        r = residual_local(u, alpha, h, source)
        residual_calls += 1
        rms = float(torch.linalg.vector_norm(r) / math.sqrt(n))
        history.append(rms)
        if rms < rms_tol:
            converged = True
            break
        if outer == max_outer:
            break
        tangent = assemble_local_ad_tangent(u, alpha, h)
        lu = splu(tangent)
        factorizations += 1
        step = torch.tensor(lu.solve(-r.numpy()), dtype=torch.float64)
        linear_solves += 1
        accepted = False
        for level in range(max_backtracks):
            candidate = u + 2.0 ** (-level) * step
            trial_residual = residual_local(candidate, alpha, h, source)
            residual_calls += 1
            trial = float(torch.linalg.vector_norm(trial_residual) / math.sqrt(n))
            if trial < rms * (1.0 - 1e-4 * 2.0 ** (-level)):
                u = candidate
                backtracks += level
                accepted = True
                break
        if not accepted:
            break
    seconds = time.perf_counter() - t0
    relative_l2 = None
    if truth is not None:
        relative_l2 = float(
            torch.linalg.vector_norm(u - truth) / torch.linalg.vector_norm(truth)
        )
    return {
        "converged": converged,
        "residual": float(history[-1]),
        "history": history,
        "iterations": len(history) - 1,
        "relative_l2": relative_l2,
        "seconds": seconds,
        "factorizations": factorizations,
        "linear_solves": linear_solves,
        "backtracks": backtracks,
        "outer_residual_calls": residual_calls,
        "residual_mismatch_vs_reference": residual_mismatch,
    }
