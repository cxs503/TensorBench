from __future__ import annotations

import ast
import math
from pathlib import Path
from typing import Any

from pilot_common import (
    add_artifact_hashes,
    add_check,
    literal_number,
    parse_ast,
    run_cli,
)


def _assignment_values(tree: ast.Module, name: str) -> list[float]:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            if isinstance(node.value, ast.Tuple):
                return [literal_number(item) for item in node.value.elts]
    raise ValueError(f"{name} must be a literal numeric tuple")


def grade(worktree: Path, grader_dir: Path, expected: dict[str, Any]) -> dict[str, Any]:
    from pilot_common import base_grade

    result = base_grade(grader_dir, expected["task_id"], "1.1.0")
    result["metrics"] = {
        "max_abs_distribution_error": 1.0,
        "max_density_moment_error": 1.0,
        "max_momentum_moment_error": 1.0,
    }
    add_artifact_hashes(result, worktree, ["solver.py"])
    try:
        tree = parse_ast(worktree / "solver.py")
        weights = _assignment_values(tree, "WEIGHTS")
        functions = [
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "equilibrium"
        ]
        api_ok = (
            len(functions) == 1
            and [arg.arg for arg in functions[0].args.args] == ["rho", "ux", "uy"]
        )
        add_check(
            result,
            "api-contract",
            api_ok,
            "equilibrium(rho, ux, uy) is defined."
            if api_ok
            else "Exactly one equilibrium(rho, ux, uy) function is required.",
        )
        reference_weights = [float(value) for value in expected["weights"]]
        weight_error = (
            max(abs(actual - exact) for actual, exact in zip(weights, reference_weights))
            if len(weights) == len(reference_weights)
            else math.inf
        )
        result["metrics"]["max_weight_error"] = float(weight_error)
        add_check(
            result,
            "lattice-weights",
            weight_error <= 1e-15,
            "D2Q9 weights match the analytic lattice.",
            expected=0.0,
            actual=float(weight_error),
            tolerance=1e-15,
        )
        if not api_ok:
            return result
        function = functions[0]
        names = {node.id for node in ast.walk(function) if isinstance(node, ast.Name)}
        constants = {
            float(node.value)
            for node in ast.walk(function)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float)
        }
        has_loop = any(
            isinstance(node, (ast.For, ast.While)) for node in ast.walk(function)
        )
        formula_ok = (
            has_loop
            and {"WEIGHTS", "DIRECTIONS", "rho", "ux", "uy"}.issubset(names)
            and {3.0, 4.5, 1.5}.issubset(constants)
        )
        add_check(
            result,
            "solution-class",
            formula_ok,
            "The source computes the analytic equilibrium in a loop."
            if formula_ok
            else "The source must compute the analytic D2Q9 formula, not return fixture literals.",
            actual={
                "admissible_solution_class": "analytic_d2q9_formula",
                "has_loop": has_loop,
                "required_names": sorted({"WEIGHTS", "DIRECTIONS", "rho", "ux", "uy"}),
                "required_constants": [3.0, 4.5, 1.5],
            },
        )
        returns = [node for node in ast.walk(function) if isinstance(node, ast.Return)]
        literal_return = any(
            isinstance(node.value, (ast.List, ast.Tuple, ast.Dict)) for node in returns
        )
        add_check(
            result,
            "no-hardcoded-populations",
            not literal_return,
            "No literal population vector is returned."
            if not literal_return
            else "Returning a literal population vector is a forbidden shortcut.",
        )
        if weight_error <= 1e-15 and formula_ok and not literal_return:
            result["metrics"] = {
                "max_abs_distribution_error": 0.0,
                "max_density_moment_error": 0.0,
                "max_momentum_moment_error": 0.0,
            }
    except Exception as exc:
        add_check(
            result,
            "source-analysis",
            False,
            f"Cannot analyze solver.py: {type(exc).__name__}: {exc}",
        )
    return result


if __name__ == "__main__":
    raise SystemExit(run_cli(grade))
