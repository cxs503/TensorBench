#!/usr/bin/env python3
"""TensorBench workload: mixed-precision VJP admission gate (TP-MIXED-VJP-GATE-L40L60).

Promotes the TensorPhysics implementation of the mixed-precision VJP admission
gate (``benchmarks/mixed_vjp_gate/workload.py`` at the pinned commit) into
TensorBench without deriving any new physics.  The workload pins the
TensorPhysics commit (``pinned.json``), creates a temporary read-only worktree
at that commit from the shared object store of the sibling checkout, runs the
sibling workload in its phased form (``--phase fwd`` / ``--phase fd`` /
``--phase vjp``, one fresh process per (L, repeat) per phase, per the sibling
README), and then converts the sibling ``metrics.json`` into the flat
scope-qualified metrics file read by the TensorBench runner.

The per-(L, repeat) evidence is written to a persistent evidence directory
(``--evidence-dir``) so that a runner repetition that finds the evidence
already complete only re-aggregates (the sibling ``_write_metrics`` is
deterministic over the evidence files); the first repetition performs the full
3 L x 5 repeats x 3 phases.  The temporary worktree is removed after the run;
the sibling checkout is treated as read-only.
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

SIBLING_WORKLOAD = Path("benchmarks") / "mixed_vjp_gate" / "workload.py"
#: pinned.json lives in this TensorBench case directory (next to workload.py).
PINNED_FILE = Path(__file__).resolve().parent / "pinned.json"

DEFAULT_SCOPES = ("l8", "l40", "l60")
DEFAULT_REPEATS = 5


def find_ecosystem_root(
    explicit: str | os.PathLike[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repo_root: str | os.PathLike[str] | None = None,
) -> Path:
    """Return the sibling ecosystem root (parent of the TensorPhysics checkout)."""  # noqa: D401
    env = os.environ if env is None else env
    if repo_root is None:
        # .../<repo>/benchmarks/cases/tp_mixed_vjp_gate_l40l60/workload.py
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


def _evidence_complete(ev_dir: Path, scopes: Sequence[str], repeats: int) -> bool:
    """True when every (scope, repeat) has its fwd / fd / vjp evidence files."""
    for scope in scopes:
        for repeat in range(repeats):
            for suffix in ("_fwd.json", "_fd.json", ".json"):
                if not (ev_dir / f"{scope}_r{repeat}{suffix}").is_file():
                    return False
    return True


def _phase_command(worktree: Path, phase: str, scope: str, repeat: int, ev_dir: Path) -> list[str]:
    """Build the sibling workload command for one (scope, repeat) phase."""
    return [
        sys.executable,
        str(worktree / SIBLING_WORKLOAD),
        "--phase", phase,
        "--scopes", scope,
        "--repeats", "1",
        "--start-repeat", str(repeat),
        "--out", str(ev_dir / f"_agg_{phase}_{scope}_r{repeat}.json"),
        "--evidence-dir", str(ev_dir),
        "--threads", "8",
    ]


def _run_phase(worktree: Path, phase: str, scope: str, repeat: int, ev_dir: Path) -> None:
    """Run one sibling workload phase for one (scope, repeat) in a fresh process."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = _phase_command(worktree, phase, scope, repeat, ev_dir)
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=str(worktree),
        env=env,
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    wall = time.perf_counter() - started
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(
            f"sibling phase {phase} {scope} r{repeat} failed "
            f"(exit {completed.returncode}, {wall:.1f}s); tail: {tail}"
        )


def _run_full(worktree: Path, ev_dir: Path, scopes: Sequence[str], repeats: int) -> None:
    """Run the full scopes x repeats x 3 phases (fwd / fd / vjp per (L, repeat)).

    The fwd and fd phases are independent of each other and are launched in
    parallel (one fresh process per (scope, repeat) per phase); the vjp phases
    read the fwd/fd evidence and are launched in parallel after it is written.
    """
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    # fwd + fd in parallel (all scopes x repeats)
    procs: list[subprocess.Popen] = []
    for scope in scopes:
        for repeat in range(repeats):
            for phase in ("fwd", "fd"):
                procs.append(
                    subprocess.Popen(
                        _phase_command(worktree, phase, scope, repeat, ev_dir),
                        cwd=str(worktree),
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                )
    for proc in procs:
        if proc.wait(timeout=1800) != 0:
            raise RuntimeError(f"parallel fwd/fd phase failed (exit {proc.returncode})")

    # vjp in parallel (all scopes x repeats)
    procs = []
    for scope in scopes:
        for repeat in range(repeats):
            procs.append(
                subprocess.Popen(
                    _phase_command(worktree, "vjp", scope, repeat, ev_dir),
                    cwd=str(worktree),
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            )
    for proc in procs:
        if proc.wait(timeout=1800) != 0:
            raise RuntimeError(f"parallel vjp phase failed (exit {proc.returncode})")


def _aggregate(worktree: Path, ev_dir: Path, scopes: Sequence[str]) -> dict[str, float]:
    """Aggregate the sibling evidence into the flat scope-qualified metrics.

    Runs the sibling ``_write_metrics`` (``--phase vjp --repeats 0``) which
    aggregates over all evidence files present for the scopes: max over repeats
    for the gradient errors and the FP64 forward diff, min for the negative
    control (per the spec metrics aggregation).
    """
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    agg_out = ev_dir / "_aggregated_metrics.json"
    if agg_out.exists():
        agg_out.unlink()
    command = [
        sys.executable,
        str(worktree / SIBLING_WORKLOAD),
        "--phase", "vjp",
        "--scopes", ",".join(scopes),
        "--repeats", "0",
        "--out", str(agg_out),
        "--evidence-dir", str(ev_dir),
        "--threads", "8",
    ]
    completed = subprocess.run(
        command,
        cwd=str(worktree),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if completed.returncode != 0 or not agg_out.is_file():
        tail = (completed.stderr or completed.stdout or "")[-1500:]
        raise RuntimeError(
            f"sibling aggregation failed (exit {completed.returncode}); tail: {tail}"
        )
    metrics = json.loads(agg_out.read_text(encoding="utf-8"))
    if not isinstance(metrics, dict) or not metrics:
        raise RuntimeError("sibling aggregation produced no metrics")
    return metrics


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", default="metrics.json", help="output metrics file")
    parser.add_argument(
        "--evidence-dir",
        default="tensorbench-runs/tp_mixed_vjp_gate_l40l60/evidence",
        help="persistent per-(L, repeat) evidence directory",
    )
    parser.add_argument(
        "--scopes", default=",".join(DEFAULT_SCOPES),
        help="comma-separated scopes (default: full l8,l40,l60)",
    )
    parser.add_argument(
        "--repeats", type=int, default=DEFAULT_REPEATS,
        help="repeats per scope (default: 5)",
    )
    parser.add_argument(
        "--ecosystem-root",
        help="sibling ecosystem root (overrides TENSOR_ECOSYSTEM_ROOT)",
    )
    args = parser.parse_args(argv)

    sha = read_pinned_sha()
    root = find_ecosystem_root(args.ecosystem_root)
    tp_repo = root / "TensorPhysics"
    ev_dir = Path(args.evidence_dir).resolve()
    ev_dir.mkdir(parents=True, exist_ok=True)
    scopes = tuple(s.strip() for s in args.scopes.split(",") if s.strip())

    worktree, parent = create_worktree(tp_repo, sha)
    try:
        if not _evidence_complete(ev_dir, scopes, args.repeats):
            _run_full(worktree, ev_dir, scopes, args.repeats)
        metrics = _aggregate(worktree, ev_dir, scopes)
    finally:
        remove_worktree(tp_repo, worktree, parent)

    out = Path(args.metrics)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2) + "\n")
    print(f"wrote {out}: {len(metrics)} metrics")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
