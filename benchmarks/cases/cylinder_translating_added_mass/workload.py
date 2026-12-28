#!/usr/bin/env python3
"""TensorBench workload: translating-cylinder added mass against the closed-form Lamb reference.

Promotes the verified sibling TensorBEM case ``CYLINDER-TRANSLATING-ADDED-MASS-64``
into TensorBench without deriving any new physics.  The workload pins the
sibling TensorBEM commit (``pinned.json``), creates a temporary read-only
worktree at that commit from the shared object store of the sibling checkout,
executes the sibling one-command reproduction::

    PYTHONPATH=src python3 benchmarks/cylinder_translating_added_mass/run.py --output <dir>

and then converts the sibling ``result.json`` into

* the flat numeric metrics file read by the TensorBench runner, and
* a provenance summary artifact (``reference_artifact.json``) that keeps the
  reference values, the primary result, the convergence table and the
  cross-check markers verbatim from the sibling artifact.

The temporary worktree is removed after the run; the sibling checkout is
treated as read-only (only its ``src`` tree is put on ``PYTHONPATH`` and the
case module writes into an output directory that lives outside the worktree).

Sibling checkout discovery (first hit wins):
    --tensorbem-repo PATH, $TENSORBEM_REPO, $TENSORBEM_SRC (parent of a ``.../src``
    directory), and finally the sibling directory ``TensorBEM`` next to this
    repository checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

SIBLING_CASE_SOURCE = Path("benchmarks") / "cylinder_translating_added_mass" / "run.py"
SIBLING_COMMITTED_ARTIFACT = (
    Path("benchmarks") / "cylinder_translating_added_mass" / "result.json"
)
#: pinned.json lives in this TensorBench case directory (next to workload.py).
PINNED_FILE = Path(__file__).resolve().parent / "pinned.json"

#: Non-timing metrics emitted into the TensorBench metrics file.
SCALAR_METRICS = (
    "added_mass_relative_error",
    "added_mass_per_unit_span",
    "symmetry_error",
    "condition_number",
    "max_relative_residual_l2",
    "area_ratio",
    "observed_error_order",
    "crosscheck_relative_error",
    "crosscheck_relative_gap_vs_primary",
    "discrete_geometry_relative_error",
    "sibling_wall_seconds",
)

#: Timing metric excluded from the numeric (physics) reconciliation: wall time
#: legitimately differs between machines and runs.
TIMING_METRICS = ("sibling_wall_seconds",)


def find_sibling_repo(
    explicit: str | os.PathLike[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repo_root: str | os.PathLike[str] | None = None,
) -> tuple[Path, Path]:
    """Return ``(tensorbem_repo_root, src_dir)`` of the sibling TensorBEM checkout."""
    env = os.environ if env is None else env
    if repo_root is None:
        # .../<repo>/benchmarks/cases/cylinder_translating_added_mass/workload.py
        repo_root = Path(__file__).resolve().parents[3]
    repo_root = Path(repo_root)

    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    for key in ("TENSORBEM_REPO", "TENSORBEM_SRC"):
        value = env.get(key)
        if value:
            candidates.append(Path(value))
    candidates.append(repo_root.parent / "TensorBEM")

    tried: list[str] = []
    for candidate in candidates:
        root = candidate.parent if candidate.name == "src" else candidate
        src = root / "src"
        tried.append(str(root))
        if (root / SIBLING_CASE_SOURCE).is_file():
            return root, src
    raise FileNotFoundError(
        "sibling TensorBEM checkout not found (looked for "
        f"{SIBLING_CASE_SOURCE.as_posix()} under: {', '.join(tried)}); "
        "pass --tensorbem-repo or set TENSORBEM_REPO"
    )


def read_pinned_sha() -> str:
    """Read the pinned TensorBEM commit from ``pinned.json`` (this case directory)."""
    if not PINNED_FILE.is_file():
        raise FileNotFoundError(f"pinned.json not found: {PINNED_FILE}")
    try:
        pinned = json.loads(PINNED_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"cannot read pinned.json: {type(exc).__name__}") from exc
    commit = (pinned.get("repositories") or {}).get("TensorBEM", {}).get("commit")
    if not commit or not isinstance(commit, str):
        raise ValueError("pinned.json: repositories.TensorBEM.commit must be a non-empty string")
    return commit


def create_worktree(repo_root: Path, sha: str) -> tuple[Path, Path]:
    """Create a temporary read-only worktree at ``sha``; return (worktree, parent)."""
    parent = Path(tempfile.mkdtemp(prefix="tensorbem_ro_"))
    worktree = parent / "checkout"
    completed = subprocess.run(
        ["git", "-C", str(repo_root), "worktree", "add", "--detach", str(worktree), sha],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(f"git worktree add failed (exit {completed.returncode}); tail: {tail}")
    return worktree, parent


def remove_worktree(repo_root: Path, worktree: Path, parent: Path) -> None:
    """Remove the temporary worktree and its parent directory."""
    subprocess.run(
        ["git", "-C", str(repo_root), "worktree", "remove", "--force", str(worktree)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    try:
        parent.rmdir()
    except OSError:
        pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sibling_revision(repo_root: Path, sha: str) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short=12", sha],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def run_sibling_case(
    worktree: Path,
    output_dir: Path,
    *,
    timeout: float = 600.0,
) -> tuple[dict[str, Any], Path, float]:
    """Run the sibling one-command reproduction; return results, path, wall."""
    output_dir.mkdir(parents=True, exist_ok=True)
    src_dir = worktree / "src"
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(src_dir) + (os.pathsep + existing if existing else "")
    # never leave byte-code caches inside the read-only sibling worktree
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable,
        str(worktree / SIBLING_CASE_SOURCE),
        "--output",
        str(output_dir / "result.json"),
    ]
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(worktree),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    wall_seconds = time.perf_counter() - started
    results_path = output_dir / "result.json"
    if completed.returncode != 0 or not results_path.is_file():
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(
            f"sibling case failed (exit {completed.returncode}); tail: {tail}"
        )
    results = json.loads(results_path.read_text(encoding="utf-8"))
    return results, results_path, wall_seconds


def extract_metrics(results: Mapping[str, Any]) -> dict[str, float]:
    """Flatten the sibling ``result.json`` into TensorBench metric numbers.

    Pure function: every number is copied from the sibling artifact, nothing is
    recomputed or re-tuned here.
    """
    primary = results["primary"]
    metrics: dict[str, float] = {
        "added_mass_relative_error": float(primary["relative_error"]),
        "added_mass_per_unit_span": float(primary["added_mass_per_unit_span"]),
        "symmetry_error": float(primary["symmetry_error"]),
        "condition_number": float(primary["condition_number"]),
        "max_relative_residual_l2": float(primary["max_relative_residual_l2"]),
        "area_ratio": float(primary["area_ratio"]),
        "observed_error_order": float(results["observed_error_order"]),
        "sibling_wall_seconds": float(results["runtime_seconds"]),
    }
    crosscheck = results.get("crosscheck_dirichlet_energy")
    if crosscheck is not None:
        metrics["crosscheck_relative_error"] = float(crosscheck["relative_error_vs_closed_form"])
        metrics["crosscheck_relative_gap_vs_primary"] = float(
            crosscheck["relative_gap_vs_primary"]
        )
    discrete = results.get("discrete_geometry_reference")
    if discrete is not None:
        metrics["discrete_geometry_relative_error"] = float(
            discrete["relative_error_vs_closed_form"]
        )
    return metrics


def reconcile(
    metrics: Mapping[str, float],
    committed_artifact: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Compare this run's metrics with the sibling repository's committed artifact."""
    if committed_artifact is None:
        return None
    try:
        baseline = extract_metrics(committed_artifact)
    except (KeyError, TypeError, ValueError) as exc:
        return {"error": f"cannot extract metrics from committed artifact: {type(exc).__name__}"}
    diffs = {
        name: abs(float(metrics[name]) - float(baseline[name]))
        for name in sorted(set(metrics) & set(baseline))
        if name not in TIMING_METRICS
    }
    return {
        "source": SIBLING_COMMITTED_ARTIFACT.as_posix(),
        "compared_metrics": len(diffs),
        "max_abs_metric_diff": max(diffs.values()) if diffs else None,
        "per_metric_abs_diff": diffs,
        "timing_metrics_compared": [
            {
                "name": name,
                "this_run": float(metrics[name]),
                "sibling_artifact": float(baseline[name]),
            }
            for name in TIMING_METRICS
            if name in metrics and name in baseline
        ],
    }


def build_artifact(
    results: Mapping[str, Any],
    metrics: Mapping[str, float],
    *,
    revision: str,
    wall_seconds: float,
    results_sha256: str,
    reconciliation: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Provenance summary artifact for the promoted case."""
    return {
        "schema": "tensorbench.cylinder_translating_added_mass.reference-artifact/v1",
        "promoted_from": {
            "repo": "TensorBEM",
            "case_id": results.get("workload"),
            "schema": results.get("schema"),
            "revision": revision,
            "command": (
                "PYTHONPATH=src python3 "
                "benchmarks/cylinder_translating_added_mass/run.py "
                "--output <sibling_output_dir>"
            ),
            "repro_cmd_documented": results.get("reproduce"),
            "results_sha256": results_sha256,
            "wall_seconds": float(wall_seconds),
            "sibling_reported_wall_seconds": float(metrics["sibling_wall_seconds"]),
        },
        "physics": results["physics"],
        "reference": results["reference"],
        "params": results["params"],
        "primary": {
            "panels": results["primary"]["panels"],
            "radius": results["primary"]["radius"],
            "density": results["primary"]["density"],
            "motion_axis": results["primary"]["motion_axis"],
            "added_mass_per_unit_span": results["primary"]["added_mass_per_unit_span"],
            "closed_form_added_mass_per_unit_span": results["primary"][
                "closed_form_added_mass_per_unit_span"
            ],
            "relative_error": results["primary"]["relative_error"],
            "symmetry_error": results["primary"]["symmetry_error"],
            "condition_number": results["primary"]["condition_number"],
            "max_relative_residual_l2": results["primary"]["max_relative_residual_l2"],
            "area_ratio": results["primary"]["area_ratio"],
        },
        "symmetry": results["symmetry"],
        "convergence": results["convergence"],
        "observed_error_order": results["observed_error_order"],
        "discrete_geometry_reference": results["discrete_geometry_reference"],
        "crosscheck_dirichlet_energy": results.get("crosscheck_dirichlet_energy"),
        "verdict": results["verdict"],
        "reconciliation": dict(reconciliation) if reconciliation is not None else None,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tensorbem-repo",
        default=None,
        help="Path to a TensorBEM checkout (defaults to $TENSORBEM_REPO / sibling dir)",
    )
    parser.add_argument(
        "--sibling-output",
        default="tensorbench-runs/cylinder_translating_added_mass/sibling_case",
        help="Directory for the raw sibling case outputs",
    )
    parser.add_argument(
        "--metrics",
        default="metrics.json",
        help="Flat metrics file consumed by the TensorBench runner",
    )
    parser.add_argument(
        "--artifact",
        default=None,
        help="Optional provenance summary artifact (reference_artifact.json)",
    )
    parser.add_argument("--timeout", type=float, default=600.0, help="Sibling case timeout [s]")
    args = parser.parse_args(argv)

    repo_root, _src_dir = find_sibling_repo(args.tensorbem_repo)
    sha = read_pinned_sha()
    worktree, worktree_parent = create_worktree(repo_root, sha)
    try:
        # The sibling module runs with cwd = the worktree, so every path handed
        # to it must be absolute: nothing is written inside the worktree.
        sibling_output = Path(args.sibling_output).resolve()
        results, results_path, wall_seconds = run_sibling_case(
            worktree, sibling_output, timeout=args.timeout
        )
        metrics = extract_metrics(results)

        committed_path = repo_root / SIBLING_COMMITTED_ARTIFACT
        committed = None
        if committed_path.is_file():
            try:
                committed = json.loads(committed_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                committed = None
        reconciliation = reconcile(metrics, committed)

        artifact = build_artifact(
            results,
            metrics,
            revision=_sibling_revision(repo_root, sha),
            wall_seconds=wall_seconds,
            results_sha256=_sha256(results_path),
            reconciliation=reconciliation,
        )

        metrics_path = Path(args.metrics).resolve()
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        metrics_path.write_text(
            json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

        if args.artifact:
            artifact_path = Path(args.artifact).resolve()
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_text(
                json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

        print(
            json.dumps(
                {
                    "sibling_case": results.get("workload"),
                    "pinned_sha": sha,
                    "added_mass_relative_error": metrics["added_mass_relative_error"],
                    "added_mass_per_unit_span": metrics["added_mass_per_unit_span"],
                    "criterion": results["verdict"]["criterion"],
                    "verdict": results["verdict"]["status"],
                    "wall_seconds": wall_seconds,
                },
                indent=2,
            )
        )
        return 0
    finally:
        remove_worktree(repo_root, worktree, worktree_parent)


if __name__ == "__main__":
    raise SystemExit(main())
