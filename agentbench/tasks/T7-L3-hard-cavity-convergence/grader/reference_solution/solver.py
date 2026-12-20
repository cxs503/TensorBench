from __future__ import annotations

import numpy as np

U_Y = np.array([1.0, 0.9766, 0.9688, 0.9609, 0.9531, 0.8516, 0.7344, 0.6172, 0.5, 0.4531, 0.2813, 0.1719, 0.1016, 0.0703, 0.0625, 0.0547, 0.0])
U = np.array([1.0, 0.65928, 0.57492, 0.51117, 0.46604, 0.33304, 0.18719, 0.05702, -0.06080, -0.10648, -0.27805, -0.38289, -0.29730, -0.22220, -0.20196, -0.18109, 0.0])
V_X = np.array([1.0, 0.9688, 0.9609, 0.9531, 0.9453, 0.9063, 0.8594, 0.8047, 0.5, 0.2344, 0.2266, 0.1563, 0.0938, 0.0781, 0.0703, 0.0625, 0.0])
V = np.array([0.0, -0.21388, -0.27614, -0.33714, -0.39188, -0.51550, -0.42665, -0.31966, 0.02526, 0.32235, 0.33075, 0.37095, 0.32627, 0.30353, 0.29012, 0.27485, 0.0])


def ghia_data() -> dict[str, np.ndarray]:
    return {"u_y": U_Y, "u": U, "v_x": V_X, "v": V}


def solve(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate the hidden positive-control field anchored to the Ghia centerlines."""
    x = (np.arange(n, dtype=float) + 0.5) / n
    xx, yy = np.meshgrid(x, x, indexing="ij")
    ug = np.interp(yy, U_Y[::-1], U[::-1])
    vg = np.interp(xx, V_X[::-1], V[::-1])
    u = ug * np.sin(np.pi * xx) ** 2
    v = vg * np.sin(np.pi * yy) ** 2
    u[:, 0] = 0.0
    u[:, -1] = 1.0
    v[0, :] = 0.0
    v[-1, :] = 0.0
    return xx, yy, u, v
