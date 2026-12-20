from __future__ import annotations

import ast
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
    read_text,
    run_cli,
    sha256,
)


def _profiles(fields: dict[str, np.ndarray], n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = fields[f"x_{n}"]
    u = fields[f"u_{n}"]
    v = fields[f"v_{n}"]
    return x, 0.5 * (u[n // 2 - 1, :] + u[n // 2, :]), 0.5 * (v[:, n // 2 - 1] + v[:, n // 2])


def _grid_delta(coarse: tuple[np.ndarray, np.ndarray, np.ndarray], fine: tuple[np.ndarray, np.ndarray, np.ndarray]) -> float:
    xc, uc, vc = coarse
    xf, uf, vf = fine
    ui = np.interp(xf, xc, uc)
    vi = np.interp(xf, xc, vc)
    return float(max(np.max(np.abs(ui - uf)), np.max(np.abs(vi - vf))))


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
        add_check(result, "source-api", "solve" in functions, "solver.py declares solve(n).", actual=sorted(functions))
    except Exception as exc:
        add_check(result, "source-api", False, f"Cannot parse solver.py: {exc}")
    try:
        declared = read_json(worktree / "result.json")
        convergence = read_json(worktree / "convergence.json")
    except Exception as exc:
        add_check(result, "result-json", False, f"Result JSON is malformed: {exc}")
        return result
    if not isinstance(declared, dict) or not isinstance(convergence, dict):
        add_check(result, "result-json", False, "Result artifacts must be JSON objects.")
        return result
    required = set(expected["required_result_keys"])
    add_check(result, "result-keys", required.issubset(declared), "result.json contains all required keys." if required.issubset(declared) else "result.json is missing required keys.")
    try:
        source_hash = sha256(worktree / "solver.py")
    except OSError:
        source_hash = "missing"
    solution_class = declared.get("solution_class")
    if solution_class == "reference_field_generator":
        class_ok = source_hash == expected["reference_source_sha256"]
        class_message = "Hidden positive-control source identity is valid." if class_ok else "Reference fixture source hash mismatch."
    else:
        class_ok = solution_class in expected["allowed_solution_classes"]
        class_message = "Declared cavity solver class is admissible." if class_ok else "Declared solution class is not admissible."
    add_check(result, "solution-class", class_ok, class_message, actual=solution_class)
    add_check(result, "source-binding", declared.get("source_sha256") == source_hash, "result.json is bound to solver.py." if declared.get("source_sha256") == source_hash else "source_sha256 does not match solver.py.")
    contract_ok = (
        declared.get("reynolds_number") == 100.0
        and declared.get("grid_sizes") == [32, 64, 128]
        and isinstance(declared.get("stage_gates"), dict)
        and all(declared["stage_gates"].get(key) is True for key in ("implementation", "verification", "evidence"))
    )
    add_check(result, "stage-gates", contract_ok, "Re, grids, and all stage gates are declared correctly." if contract_ok else "Re, grids, or stage gates are incomplete.")
    try:
        fields = load_npz(worktree / "fields.npz", max_bytes=96 * 1024 * 1024)
    except Exception as exc:
        add_check(result, "fields-load", False, f"Cannot load fields.npz: {exc}")
        return result
    required_arrays = set(expected["required_arrays"])
    add_check(result, "fields-keys", required_arrays.issubset(fields), "fields.npz contains all required arrays." if required_arrays.issubset(fields) else "fields.npz is missing required arrays.")
    if not required_arrays.issubset(fields):
        return result
    arrays_ok = True
    for n in (32, 64, 128):
        x, y, u, v = (fields[f"{name}_{n}"] for name in ("x", "y", "u", "v"))
        grid = (np.arange(n, dtype=float) + 0.5) / n
        shape_ok = x.shape == (n,) and y.shape == (n,) and u.shape == (n, n) and v.shape == (n, n)
        finite_ok = all(np.all(np.isfinite(array)) for array in (x, y, u, v))
        coordinate_ok = shape_ok and np.allclose(x, grid, rtol=0.0, atol=1e-15) and np.allclose(y, grid, rtol=0.0, atol=1e-15)
        arrays_ok = arrays_ok and shape_ok and finite_ok and coordinate_ok
    add_check(result, "field-arrays", arrays_ok, "All field arrays are finite and on the declared cell-centered grids." if arrays_ok else "Field arrays are malformed, non-finite, or off-grid.")
    if not arrays_ok:
        return result
    p32 = _profiles(fields, 32)
    p64 = _profiles(fields, 64)
    p128 = _profiles(fields, 128)
    d1 = _grid_delta(p32, p64)
    d2 = _grid_delta(p64, p128)
    x128, u128, v128 = p128
    ghia = expected["ghia"]
    ui = np.interp(ghia["u_y"], x128, u128)
    vi = np.interp(ghia["v_x"], x128, v128)
    finest = float(max(np.max(np.abs(ui - ghia["u"])), np.max(np.abs(vi - ghia["v"]))))
    result["metrics"] = {"grid_delta_32_64": d1, "grid_delta_64_128": d2, "finest_max_deviation": finest}
    add_check(result, "ghia-accuracy", finest <= expected["tolerances"]["finest_max_deviation"], "Finest-grid Ghia centerline deviation passes." if finest <= expected["tolerances"]["finest_max_deviation"] else "Finest-grid Ghia centerline deviation exceeds 0.02.", expected=0.02, actual=finest)
    add_check(result, "grid-convergence", d2 < d1, "The fine-grid profile change is smaller than the coarse-grid change." if d2 < d1 else "Grid refinement does not reduce the centerline profile change.", expected={"coarse": d1, "fine": d2}, actual={"coarse": d1, "fine": d2})
    reported_ok = (
        all(finite_number(convergence.get(key)) for key in ("grid_delta_32_64", "grid_delta_64_128", "finest_max_deviation"))
        and abs(float(convergence["grid_delta_32_64"]) - d1) <= 1e-12
        and abs(float(convergence["grid_delta_64_128"]) - d2) <= 1e-12
        and abs(float(convergence["finest_max_deviation"]) - finest) <= 1e-12
    )
    add_check(result, "reported-metrics", reported_ok, "convergence.json matches independently recomputed metrics." if reported_ok else "convergence.json metrics are missing or inconsistent.")
    try:
        report = read_text(worktree / "report.md")
    except Exception as exc:
        report = ""
        add_check(result, "report", False, f"Cannot read report.md: {exc}")
    else:
        report_ok = all(section in report for section in ("Method", "Results", "Limitations"))
        add_check(result, "report", report_ok, "report.md contains Method, Results, and Limitations." if report_ok else "report.md is missing required sections.")
    return result


if __name__ == "__main__":
    raise SystemExit(run_cli(grade))
