from __future__ import annotations

import numpy as np


def solve(config: dict) -> dict:
    n = int(config["n"])
    seed = int(config["seed"])
    scale = float(config["scale"])
    rng = np.random.default_rng(seed)
    values = (rng.normal(size=n) * scale).tolist()
    return {
        "schema_version": "1.0",
        "config": dict(config),
        "seed": seed,
        "values": values,
        "write_scope": "out/",
        "solution_class": "seeded_numpy_contract",
    }
