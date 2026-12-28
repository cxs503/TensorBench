#!/usr/bin/env python3
"""TensorBench workload: Wigley III wave resistance against Michell thin-ship theory.

Promotes the verified sibling TensorBEM case ``CASE-BEM-WIGLEY3-WAVE-RES`` into
TensorBench without deriving any new physics.  The workload locates a read-only
TensorBEM checkout and executes its one-command reproduction::

    PYTHONPATH=src python3 -m tensorbem.benchmarks.case_wigley3_wave_resistance --output <dir>

and then converts the sibling ``results.json`` into

* the flat numeric metrics file read by the TensorBench runner, and
* a provenance summary artifact (``reference_artifact.json``) that keeps the
  reference values, the per-Froude comparison table, the Cw normalisation
  conventions and the WITHHELD markers verbatim from the sibling artifact.

Sibling checkout discovery (first hit wins):
    --tensorbem-repo PATH, $TENSORBEM_REPO, $TENSORBEM_SRC (parent of a ``.../src``
    directory), and finally the sibling directory ``TensorBEM`` next to this
    repository checkout.

The sibling checkout is treated as read-only: only its ``src`` tree is put on
``PYTHONPATH`` and its case module writes into an output directory that lives
outside the sibling checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

SIBLING_MODULE = "tensorbem.benchmarks.case_wigley3_wave_resistance"
SIBLING_CASE_SOURCE = Path("tensorbem") / "benchmarks" / "case_wigley3_wave_resistance.py"
SIBLING_COMMITTED_ARTIFACT = (
    Path("benchmarks") / "verified" / "case_bem_wigley3_wave_res" / "results.json"
)

#: Panel count of the second refinement level of the sibling sweep; the sibling
#: case grades this level separately (``panels_800_vs_reference_resistance``).
SECOND_LEVEL_PANELS = 800

#: Non-Cw metrics emitted into the TensorBench metrics file.
SCALAR_METRICS = (
    "geometry_gate_max_rel_error",
    "kochin_vs_reference_max_rel_error",
    "panels_finest_vs_reference_max_rel_error",
    "panels_800_vs_reference_max_rel_error",
    "reference_quadrature_gci",
    "panels_gci",
    "panels_finest_panel_count",
    "sibling_wall_seconds",
)

#: Timing metric excluded from the numeric (physics) reconciliation: wall time
#: legitimately differs between machines and runs.
TIMING_METRICS = ("sibling_wall_seconds",)


def metric_name(prefix: str, froude_number: float) -> str:
    """Metric name for a per-Froude quantity (two decimals, e.g. ``Cw_LT_Fr0.20``)."""
    return f"{prefix}_Fr{froude_number:.2f}"


def find_sibling_src(
    explicit: str | os.PathLike[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repo_root: str | os.PathLike[str] | None = None,
) -> tuple[Path, Path]:
    """Return ``(tensorbem_repo_root, src_dir)`` of the sibling TensorBEM checkout."""
    env = os.environ if env is None else env
    if repo_root is None:
        # .../<repo>/benchmarks/cases/wigley3_wave_resistance/run_case.py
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
        if (src / SIBLING_CASE_SOURCE).is_file():
            return root, src
    raise FileNotFoundError(
        "sibling TensorBEM checkout not found (looked for src/"
        f"{SIBLING_CASE_SOURCE.as_posix()} under: {', '.join(tried)}); "
        "pass --tensorbem-repo or set TENSORBEM_REPO"
    )


def _level_error(row: Mapping[str, Any], panel_count: int) -> float:
    for level in row["panels_by_level"]:
        if int(level["panel_count"]) == int(panel_count):
            return float(level["rel_error"])
    raise ValueError(
        f"panel level with {panel_count} panels missing at Fr={row.get('froude_number')}"
    )


def extract_metrics(results: Mapping[str, Any]) -> dict[str, float]:
    """Flatten the sibling ``results.json`` into TensorBench metric numbers.

    Pure function: every number is copied from the sibling artifact, nothing is
    recomputed or re-tuned here.
    """
    geometry = results["geometry"]
    comparison = results["comparison"]
    reference = results["reference"]

    metrics: dict[str, float] = {
        "geometry_gate_max_rel_error": max(float(r["rel_error"]) for r in geometry["rows"]),
        "kochin_vs_reference_max_rel_error": max(
            float(r["kochin_rel_error"]) for r in comparison
        ),
        "panels_finest_vs_reference_max_rel_error": max(
            float(r["panels_finest_rel_error"]) for r in comparison
        ),
        "panels_800_vs_reference_max_rel_error": max(
            _level_error(r, SECOND_LEVEL_PANELS) for r in comparison
        ),
        "reference_quadrature_gci": max(
            float(case["gci"].get("gci_fine") or 0.0) for case in reference["cases"]
        ),
        "panels_gci": max(float(r["panels_gci"].get("gci_fine") or 0.0) for r in comparison),
        "panels_finest_panel_count": float(
            max(int(level["panel_count"]) for level in comparison[0]["panels_by_level"])
        ),
        "sibling_wall_seconds": float(results["wall_seconds"]),
    }
    for row in comparison:
        fr = float(row["froude_number"])
        metrics[metric_name("Cw_LT", fr)] = float(row["Cw_kochin_LT"])
        metrics[metric_name("Cw_wetted", fr)] = float(row["Cw_kochin_wetted"])
    return metrics


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sibling_revision(repo_root: Path) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short=12", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return completed.stdout.strip() or "unknown"


def run_sibling_case(
    repo_root: Path,
    src_dir: Path,
    output_dir: Path,
    *,
    timeout: float = 1800.0,
) -> tuple[dict[str, Any], Path, float, str]:
    """Run the sibling one-command reproduction; return results, path, wall, command."""
    output_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(src_dir) + (os.pathsep + existing if existing else "")
    # never leave byte-code caches inside the read-only sibling checkout
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable,
        "-m",
        SIBLING_MODULE,
        "--output",
        str(output_dir),
    ]
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    wall_seconds = time.perf_counter() - started
    results_path = output_dir / "results.json"
    if completed.returncode != 0 or not results_path.is_file():
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(
            f"sibling case failed (exit {completed.returncode}); tail: {tail}"
        )
    results = json.loads(results_path.read_text(encoding="utf-8"))
    return results, results_path, wall_seconds, " ".join(command)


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
    command: str,
    wall_seconds: float,
    results_sha256: str,
    reconciliation: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Provenance summary artifact for the promoted case."""
    table = []
    for row in results["comparison"]:
        table.append(
            {
                "froude_number": float(row["froude_number"]),
                "speed_m_s": float(row["speed"]),
                "Rw_reference_N": float(row["Rw_reference"]),
                "Rw_kochin_N": float(row["Rw_kochin"]),
                "kochin_rel_error": float(row["kochin_rel_error"]),
                "Rw_panels_finest_N": float(row["Rw_panels_finest"]),
                "panels_finest_rel_error": float(row["panels_finest_rel_error"]),
                "panels_gci": row["panels_gci"],
                "Cw_reference_LT": float(row["Cw_reference_LT"]),
                "Cw_kochin_LT": float(row["Cw_kochin_LT"]),
                "Cw_reference_wetted": float(row["Cw_reference_wetted"]),
                "Cw_kochin_wetted": float(row["Cw_kochin_wetted"]),
                "panels_by_level": row["panels_by_level"],
            }
        )
    return {
        "schema": "tensorbench.wigley3_wave_resistance.reference-artifact/v1",
        "promoted_from": {
            "repo": "TensorBEM",
            "case_id": results.get("case_id"),
            "schema": results.get("schema"),
            "revision": revision,
            "command": command,
            "repro_cmd_documented": results.get("repro_cmd"),
            "results_sha256": results_sha256,
            "wall_seconds": float(wall_seconds),
            "sibling_reported_wall_seconds": float(metrics["sibling_wall_seconds"]),
        },
        "geometry": results["geometry"],
        "fluid": results["fluid"],
        "froude_numbers": results["froude_numbers"],
        "normalisation": results["normalisation"],
        "reference": {
            "method": results["reference"]["method"],
            "formula": results["reference"]["formula"],
            "provenance": results["reference"]["provenance"],
        },
        "criteria": results["criteria"],
        "table": table,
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
        default="tensorbench-runs/wigley3_wave_resistance/sibling_case",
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
    parser.add_argument("--timeout", type=float, default=1800.0, help="Sibling case timeout [s]")
    args = parser.parse_args(argv)

    repo_root, src_dir = find_sibling_src(args.tensorbem_repo)
    # The sibling module runs with cwd = the sibling checkout, so every path
    # handed to it must be absolute: nothing is written inside TensorBEM.
    sibling_output = Path(args.sibling_output).resolve()
    results, results_path, wall_seconds, command = run_sibling_case(
        repo_root, src_dir, sibling_output, timeout=args.timeout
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
        revision=_sibling_revision(repo_root),
        command=command,
        wall_seconds=wall_seconds,
        results_sha256=_sha256(results_path),
        reconciliation=reconciliation,
    )

    metrics_path = Path(args.metrics).resolve()
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.artifact:
        artifact_path = Path(args.artifact).resolve()
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_text(
            json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    geometry_ok = bool(results["geometry"]["passed"])
    worst_kochin = metrics["kochin_vs_reference_max_rel_error"]
    worst_panels = metrics["panels_finest_vs_reference_max_rel_error"]
    print(
        json.dumps(
            {
                "sibling_case": results.get("case_id"),
                "geometry_gate_passed": geometry_ok,
                "geometry_gate_max_rel_error": metrics["geometry_gate_max_rel_error"],
                "kochin_vs_reference_max_rel_error": worst_kochin,
                "panels_finest_vs_reference_max_rel_error": worst_panels,
                "panels_800_vs_reference_max_rel_error": metrics[
                    "panels_800_vs_reference_max_rel_error"
                ],
                "wall_seconds": wall_seconds,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
