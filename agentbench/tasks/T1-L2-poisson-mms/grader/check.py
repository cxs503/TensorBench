from __future__ import annotations

import ast
import math
from pathlib import Path
from typing import Any

import numpy as np

from pilot_common import (
    add_artifact_hashes,
    add_check,
    base_grade,
    finite_number,
    load_npz,
    parse_ast,
    read_json,
    run_cli,
    sha256,
)


def _exact(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.sin(np.pi * x) * np.sin(np.pi * y) + 0.1 * x * y


def grade(worktree: Path, grader_dir: Path, expected: dict[str, Any]) -> dict[str, Any]:
    result = base_grade(grader_dir, expected["task_id"])
    add_artifact_hashes(result, worktree, expected["required_artifacts"])
    try:
        tree = parse_ast(worktree / "solver.py")
        functions = {
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        add_check(
            result,
            "source-api",
            {"analytic", "rhs", "solve"}.issubset(functions),
            "solver.py declares analytic, rhs, and solve.",
            actual=sorted(functions),
        )
    except Exception as exc:
        add_check(result, "source-api", False, f"Cannot parse solver.py: {exc}")

    try:
        declared = read_json(worktree / "result.json")
    except Exception as exc:
        add_check(result, "result-json", False, f"result.json is malformed: {exc}")
        return result
    required = set(expected["required_result_keys"])
    add_check(
        result,
        "result-keys",
        isinstance(declared, dict) and required.issubset(declared),
        "result.json contains every required key."
        if isinstance(declared, dict) and required.issubset(declared)
        else "result.json is missing required keys.",
        expected=sorted(required),
        actual=sorted(declared) if isinstance(declared, dict) else None,
    )
    if not isinstance(declared, dict):
        return result
    class_ok = (
        declared.get("solution_class") == expected["solution_class"]
        and declared.get("dimensions") == 2
        and declared.get("grid_sizes") == [32, 64]
        and declared.get("rhs_evaluated") is True
    )
    add_check(
        result,
        "solution-class",
        class_ok,
        "Declared solution class is admissible."
        if class_ok
        else "Declared method, dimension, grids, or RHS evaluation is not admissible.",
        expected={
            "solution_class": expected["solution_class"],
            "dimensions": 2,
            "grid_sizes": [32, 64],
            "rhs_evaluated": True,
        },
        actual={key: declared.get(key) for key in ("solution_class", "dimensions", "grid_sizes", "rhs_evaluated")},
    )
    try:
        source_hash = sha256(worktree / "solver.py")
    except OSError:
        source_hash = "missing"
    add_check(
        result,
        "source-binding",
        declared.get("source_sha256") == source_hash,
        "result.json is bound to the submitted solver.py."
        if declared.get("source_sha256") == source_hash
        else "source_sha256 does not match solver.py.",
        expected=source_hash,
        actual=declared.get("source_sha256"),
    )

    try:
        fields = load_npz(worktree / "fields.npz")
    except Exception as exc:
        add_check(result, "fields-load", False, f"Cannot load fields.npz: {exc}")
        return result
    required_arrays = set(expected["required_arrays"])
    add_check(
        result,
        "fields-keys",
        required_arrays.issubset(fields),
        "fields.npz contains all required arrays."
        if required_arrays.issubset(fields)
        else "fields.npz is missing required arrays.",
        expected=sorted(required_arrays),
        actual=sorted(fields),
    )
    if not required_arrays.issubset(fields):
        return result

    errors: list[float] = []
    arrays_ok = True
    for n in (32, 64):
        names = (f"x_{n}", f"y_{n}", f"u_{n}")
        if not all(name in fields for name in names):
            arrays_ok = False
            continue
        x, y, u = (fields[name] for name in names)
        grid = np.arange(1, n + 1, dtype=float) / (n + 1)
        shape_ok = x.shape == (n, n) and y.shape == (n, n) and u.shape == (n, n)
        finite_ok = all(np.all(np.isfinite(array)) for array in (x, y, u))
        coordinate_ok = (
            shape_ok
            and np.allclose(x, grid[:, None], rtol=0.0, atol=1e-15)
            and np.allclose(y, grid[None, :], rtol=0.0, atol=1e-15)
        )
        arrays_ok = arrays_ok and shape_ok and finite_ok and coordinate_ok
        if shape_ok and finite_ok:
            exact = _exact(x, y)
            denominator = float(np.sqrt(np.mean(exact**2)))
            if denominator <= 0.0:
                arrays_ok = False
                continue
            errors.append(float(np.sqrt(np.mean((u - exact) ** 2)) / denominator))
    add_check(
        result,
        "field-arrays",
        arrays_ok and len(errors) == 2,
        "Field arrays are finite, correctly shaped, and on the declared grids."
        if arrays_ok and len(errors) == 2
        else "Field arrays are malformed, non-finite, or off-grid.",
    )
    if len(errors) != 2:
        return result
    order = float(math.log(errors[0] / errors[1]) / math.log(2.0)) if errors[1] > 0 else -math.inf
    result["metrics"] = {
        "relative_l2_error_32": errors[0],
        "relative_l2_error_64": errors[1],
        "observed_order": order,
    }
    add_check(
        result,
        "accuracy-64",
        errors[1] <= expected["tolerances"]["relative_l2_64"],
        "64x64 relative L2 error passes."
        if errors[1] <= expected["tolerances"]["relative_l2_64"]
        else "64x64 relative L2 error exceeds tolerance.",
        expected=expected["tolerances"]["relative_l2_64"],
        actual=errors[1],
        tolerance=expected["tolerances"]["relative_l2_64"],
    )
    add_check(
        result,
        "convergence-order",
        order >= expected["tolerances"]["observed_order"],
        "Observed convergence order passes."
        if order >= expected["tolerances"]["observed_order"]
        else "Observed convergence order is below 1.9.",
        expected=expected["tolerances"]["observed_order"],
        actual=order,
    )
    declared_errors = declared.get("relative_l2_errors")
    declared_orders = declared.get("observed_orders")
    report_ok = (
        isinstance(declared_errors, list)
        and len(declared_errors) == 2
        and all(finite_number(value) for value in declared_errors)
        and isinstance(declared_orders, list)
        and len(declared_orders) == 1
        and finite_number(declared_orders[0])
        and max(abs(float(a) - b) for a, b in zip(declared_errors, errors)) <= 1e-12
        and abs(float(declared_orders[0]) - order) <= 1e-12
    )
    add_check(
        result,
        "reported-metrics",
        report_ok,
        "Reported metrics match the independently recomputed values."
        if report_ok
        else "Reported metrics are missing or inconsistent with fields.npz.",
    )
    return result


if __name__ == "__main__":
    raise SystemExit(run_cli(grade))
