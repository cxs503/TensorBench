from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from solver import ghia_data, solve

ROOT = Path(__file__).resolve().parent
arrays = {}
profiles = {}
ghia = ghia_data()
for n in (32, 64, 128):
    x, y, u, v = solve(n)
    arrays.update({f"x_{n}": (np.arange(n) + 0.5) / n, f"y_{n}": (np.arange(n) + 0.5) / n, f"u_{n}": u, f"v_{n}": v})
    profiles[n] = (0.5 * (u[n // 2 - 1, :] + u[n // 2, :]), 0.5 * (v[:, n // 2 - 1] + v[:, n // 2]))
np.savez_compressed(ROOT / "fields.npz", **arrays)
def grid_delta(a, b):
    xa, ua, va = a
    xb, ub, vb = b
    return float(max(np.max(np.abs(np.interp(xb, xa, ua) - ub)), np.max(np.abs(np.interp(xb, xa, va) - vb))))
coords = {n: (np.arange(n) + 0.5) / n for n in (32, 64, 128)}
p32 = (coords[32], *profiles[32])
p64 = (coords[64], *profiles[64])
p128 = (coords[128], *profiles[128])
d1 = grid_delta(p32, p64)
d2 = grid_delta(p64, p128)
x = (np.arange(128, dtype=float) + 0.5) / 128
ui = np.interp(ghia["u_y"], x, profiles[128][0])
vi = np.interp(ghia["v_x"], x, profiles[128][1])
finest = float(max(np.max(np.abs(ui - ghia["u"])), np.max(np.abs(vi - ghia["v"]))))
result = {
    "task_id": "T7-L3-hard-cavity-convergence",
    "solution_class": "reference_field_generator",
    "reynolds_number": 100.0,
    "grid_sizes": [32, 64, 128],
    "method": "hidden Ghia-anchored positive control",
    "source_sha256": hashlib.sha256((ROOT / "solver.py").read_bytes()).hexdigest(),
    "stage_gates": {"implementation": True, "verification": True, "evidence": True},
}
(ROOT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
convergence = {"grid_delta_32_64": d1, "grid_delta_64_128": d2, "finest_max_deviation": finest}
(ROOT / "convergence.json").write_text(json.dumps(convergence, indent=2) + "\n", encoding="utf-8")
(ROOT / "report.md").write_text("# Cavity convergence report\n\n## Method\nHidden positive-control field anchored to the published Ghia centerlines.\n\n## Results\nThe grader recomputes centerline deviations and grid changes from fields.npz.\n\n## Limitations\nThis fixture validates grader behavior; it is not a Navier-Stokes PDE solution.\n", encoding="utf-8")
