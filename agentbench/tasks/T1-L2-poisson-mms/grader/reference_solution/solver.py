from __future__ import annotations
import numpy as np

def analytic(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.sin(np.pi * x) * np.sin(np.pi * y) + 0.1 * x * y

def rhs(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return 2.0 * np.pi**2 * np.sin(np.pi * x) * np.sin(np.pi * y)

def solve(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    h = 1.0 / (n + 1)
    grid = np.arange(1, n + 1, dtype=float) * h
    x, y = np.meshgrid(grid, grid, indexing="ij")
    b = rhs(x, y)
    b[-1, :] += 0.1 * y[-1, :] / h**2
    b[:, -1] += 0.1 * x[:, -1] / h**2
    def apply(u: np.ndarray) -> np.ndarray:
        out = 4.0 * u
        out[1:, :] -= u[:-1, :]
        out[:-1, :] -= u[1:, :]
        out[:, 1:] -= u[:, :-1]
        out[:, :-1] -= u[:, 1:]
        return out / h**2
    u = np.zeros_like(b)
    r = b.copy()
    p = r.copy()
    rr = float(np.sum(r * r))
    for _ in range(2000):
        ap = apply(p)
        alpha = rr / float(np.sum(p * ap))
        u += alpha * p
        r -= alpha * ap
        rr_new = float(np.sum(r * r))
        if rr_new <= 1e-24 * max(1.0, float(np.sum(b * b))):
            break
        p = r + (rr_new / rr) * p
        rr = rr_new
    return x, y, u
