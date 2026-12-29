#!/usr/bin/env python3
"""TensorBench workload: shared GEMM/VJP step case (TP-GEMM-D3Q19-STEP-AD).

Promotes the TensorPhysics implementation of the shared differentiable
GEMM/VJP module (``benchmarks/gemm_vjp_step/measure.py`` at the pinned commit)
into TensorBench without deriving any new physics.  The workload pins the
TensorPhysics commit (``pinned.json``), creates a temporary read-only worktree
at that commit from the shared object store of the sibling checkout, runs the
sibling measurement::

    python3 benchmarks/gemm_vjp_step/measure.py --evidence-dir <private-tmp>

(which itself spawns one fresh process per scope -- tensorlbm / tensordg /
tensorfvm -- and extracts the solver-native paths read-only via ``git
archive`` into a private temporary directory), and then converts the sibling
``metrics.json`` into the flat scope-qualified metrics file read by the
TensorBench runner.

The ``--evidence-dir`` argument (added by the optimization ticket PR #815) is
passed to a private temporary directory so the sibling measurement never
writes into the read-only worktree; the temporary worktree and the evidence
directory are removed after the run.  The sibling checkout is treated as
read-only (only its ``src`` tree is put on ``PYTHONPATH`` and the measurement
writes into a private temporary directory).

Sibling ecosystem discovery (first hit wins):
    --ecosystem-root PATH, $TENSOR_ECOSYSTEM_ROOT, and finally the sibling
    directory ``TensorPhysics`` next to this repository checkout.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

MEASURE_SOURCE = Path("benchmarks") / "gemm_vjp_step" / "measure.py"
#: pinned.json lives in this TensorBench case directory (next to workload.py).
PINNED_FILE = Path(__file__).resolve().parent / "pinned.json"


def find_ecosystem_root(
    explicit: str | os.PathLike[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repo_root: str | os.PathLike[str] | None = None,
) -> Path:
    """Return the sibling ecosystem root (parent of the TensorPhysics checkout)."""  # noqa: D401
    env = os.environ if env is None else env
    if repo_root is None:
        # .../<repo>/benchmarks/cases/tp_gemm_d3q19_step_ad/workload.py
        repo_root = Path(__file__).resolve().parents[3]
    repo_root = Path(repo_root)

    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    for key in ("TENSOR_ECOSYSTEM_ROOT", "TENSOR_ECOSYSTEM_SRC"):
        value = env.get(key)
        if value:
            candidates.append(Path(value))
    candidates.append(repo_root.parent / "TensorPhysics")

    tried: list[str] = []
    for candidate in candidates:
        root = candidate.parent if candidate.name == "src" else candidate
        tried.append(str(root))
        if (root / "TensorPhysics").is_dir():
            return root
    raise FileNotFoundError(
        "sibling ecosystem root not found (looked for a TensorPhysics checkout "
        f"under: {', '.join(tried)}); "
        "pass --ecosystem-root or set TENSOR_ECOSYSTEM_ROOT"
    )


def read_pinned_sha() -> str:
    """Read the pinned TensorPhysics commit from ``pinned.json`` (this case directory)."""
    if not PINNED_FILE.is_file():
        raise FileNotFoundError(f"pinned.json not found: {PINNED_FILE}")
    try:
        pinned = json.loads(PINNED_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"cannot read pinned.json: {type(exc).__name__}") from exc
    commit = (pinned.get("repositories") or {}).get("TensorPhysics", {}).get("commit")
    if not commit or not isinstance(commit, str):
        raise ValueError(
            "pinned.json: repositories.TensorPhysics.commit must be a non-empty string"
        )
    return commit


def create_worktree(repo_root: Path, sha: str) -> tuple[Path, Path]:
    """Create a temporary read-only worktree at ``sha``; return (worktree, parent)."""
    parent = Path(tempfile.mkdtemp(prefix="tp_ro_"))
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


def run_measurement(
    worktree: Path,
    ecosystem_root: Path,
    *,
    timeout: float = 600.0,
) -> dict[str, float]:
    """Run the sibling measurement; return the flat scope-qualified metrics.

    The measurement's ``--evidence-dir`` (added by PR #815) is pointed at a
    private temporary directory so the sibling measurement never writes into
    the read-only worktree; the merged ``metrics.json`` is read back from that
    directory.
    """
    ev_dir = Path(tempfile.mkdtemp(prefix="tp_ev_"))
    env = dict(os.environ)
    env["TENSOR_ECOSYSTEM_ROOT"] = str(ecosystem_root)
    # never leave the measurement's own byte-code caches inside the read-only
    # sibling worktree (the sibling measurement already sets this for its
    # worker processes; set it here too for the orchestrator)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        sys.executable,
        str(worktree / MEASURE_SOURCE),
        "--evidence-dir",
        str(ev_dir),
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
    metrics_path = ev_dir / "metrics.json"
    if completed.returncode != 0 or not metrics_path.is_file():
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(
            f"sibling measurement failed (exit {completed.returncode}); tail: {tail}"
        )
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    try:
        ev_dir.rmdir()
    except OSError:
        pass
    return metrics


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", default="metrics.json", help="output metrics file")
    parser.add_argument(
        "--ecosystem-root",
        help="sibling ecosystem root (overrides TENSOR_ECOSYSTEM_ROOT)",
    )
    args = parser.parse_args(argv)

    sha = read_pinned_sha()
    root = find_ecosystem_root(args.ecosystem_root)
    tp_repo = root / "TensorPhysics"
    worktree, parent = create_worktree(tp_repo, sha)
    try:
        metrics = run_measurement(worktree, root)
    finally:
        remove_worktree(tp_repo, worktree, parent)

    out = Path(args.metrics)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"wrote {out}: {len(metrics)} metrics")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
