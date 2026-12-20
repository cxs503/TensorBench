from __future__ import annotations

import numpy as np


def analytic(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    raise NotImplementedError


def rhs(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    raise NotImplementedError


def solve(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    raise NotImplementedError
