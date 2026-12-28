"""Freshness gate: the committed case index must match a fresh generator build.

Runs the committed generator in a subprocess with ``--check`` (the exact
command the CI contract uses) and asserts exit code 0. On failure the tail of
the generator's output is surfaced so the stale file is obvious from the
pytest report.

This complements ``test_tp_ci_arch_matrix_case.py::test_committed_index_matches_fresh_build_and_covers_every_case``
(which compares the committed file against an in-process ``build_index`` call)
by pinning the *CLI* contract: a future change that makes ``--check`` fail
for any reason (stale file, unreadable spec, duplicate ids) turns the suite
red here.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BUILD_INDEX = REPO_ROOT / "benchmarks" / "cases" / "build_index.py"


def test_case_index_check_exits_zero():
    proc = subprocess.run(
        [sys.executable, str(BUILD_INDEX), "--check"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    tail = "\n".join((proc.stdout + proc.stderr).splitlines()[-10:])
    assert proc.returncode == 0, (
        f"case index is stale or the generator failed "
        f"(exit code {proc.returncode}); tail of --check output:\n{tail}"
    )
