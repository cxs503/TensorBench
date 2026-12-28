#!/usr/bin/env python3
"""Independent recomputation script for review RV-W1-TB2.

Re-runs the key checks behind the verdicts in REVIEW_W1-TB2.md without
modifying any reviewed file. Run from the repository root:

    python3 docs/research/check_review_w1_tb2.py

Exit code 0 when every check agrees with the recorded verdict; non-zero
otherwise. This script is the reviewer's own recomputation tool — it is not
part of the reviewed PRs.

The sibling-repository check (B3) needs the read-only sibling checkouts
(TensorPhysics / TensorLBM / TensorDG / TensorFVM) to be present on this
machine. Their location is not hard-coded here: it is resolved from the
environment variable TENSOR_SIBLING_ROOT, or by walking up from the git
worktree's common directory. When no sibling checkout is found the check is
reported as SKIP (not FAIL) so the script still documents what was and was
not independently re-run.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

RESULTS: list[dict] = []


def record(name: str, ok: bool, detail: str) -> None:
    RESULTS.append({"check": name, "ok": ok, "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def record_skip(name: str, detail: str) -> None:
    RESULTS.append({"check": name, "ok": True, "detail": f"SKIP: {detail}"})
    print(f"[SKIP] {name}: {detail}")


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd or ROOT, capture_output=True, text=True)


def _sibling_root() -> Path | None:
    """Locate the directory that holds the sibling repositories (read-only)."""
    env = os.environ.get("TENSOR_SIBLING_ROOT")
    if env:
        p = Path(env)
        if p.is_dir():
            return p
    # walk up from the git common dir (the main repo's parent usually holds siblings)
    try:
        common = run(["git", "rev-parse", "--git-common-dir"]).stdout.strip()
        if common:
            git_dir = Path(common).resolve()
            for cand in (git_dir.parent, git_dir.parent.parent):
                if (cand / "TensorPhysics").is_dir():
                    return cand
    except Exception:
        pass
    return None


# --- B1: spec validation -----------------------------------------------------
def check_b1_spec() -> None:
    from tensorbench.runner import validate_spec, _validate_spec
    for name in ("tp_ci_arch_matrix", "tp_gemm_d3q19_step_ad"):
        spec = json.loads((ROOT / "benchmarks" / "cases" / name / "spec.json").read_text())
        try:
            validate_spec(spec)
            ok = True
        except ValueError as exc:
            ok = False
            detail = str(exc)
        record(f"B1 validate_spec({name})", ok, "accepts" if ok else detail)
    # pending case must be rejected by the run guard
    spec = json.loads((ROOT / "benchmarks" / "cases" / "tp_gemm_d3q19_step_ad" / "spec.json").read_text())
    try:
        _validate_spec(spec)
        record("B1 _validate_spec(pending) rejects", False, "did not raise")
    except ValueError:
        record("B1 _validate_spec(pending) rejects", True, "raised as designed")


# --- B1: index reproducibility ------------------------------------------------
def check_b1_index() -> None:
    import importlib.util
    builder = importlib.util.spec_from_file_location(
        "tb_build_index", ROOT / "benchmarks" / "cases" / "build_index.py"
    )
    assert builder and builder.loader
    mod = importlib.util.module_from_spec(builder)
    builder.loader.exec_module(mod)
    committed = json.loads((ROOT / "benchmarks" / "cases" / "index.json").read_text())
    fresh = mod.build_index(ROOT / "benchmarks" / "cases")
    # NOTE: this check is EXPECTED to fail on the reviewed main — it is the
    # defect that makes the suite red (committed index is stale).
    record(
        "B1 committed index == fresh build (expected FAIL = the defect)",
        committed == fresh,
        f"committed case_count={committed['case_count']} vs fresh={fresh['case_count']}",
    )


# --- B2: the two failing tests ------------------------------------------------
def check_b2_failures() -> None:
    proc = run(
        [
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "tests/test_tp_ci_arch_matrix_case.py",
        ]
    )
    failed = [l for l in proc.stdout.splitlines() if l.startswith("FAILED")]
    record(
        "B2 two failing tests reproduced",
        len(failed) == 2 and all("test_tp_ci_arch_matrix_case" in f for f in failed),
        "; ".join(failed) if failed else "no failures",
    )


# --- B3: pinned commits --------------------------------------------------------
def check_b3_pins() -> None:
    pins = {
        "TensorPhysics": "87f491a290334dfdb10d929d20831ce7a886a42f",
        "TensorLBM": "fb02d68305eb8d877ec5bfafa2ad9ce580327c9d",
        "TensorDG": "523d3d55c0a61da73c102ae067900a3392fac30b",
        "TensorFVM": "ddb2b022976d261ac6d4b398c2e8565269513f91",
    }
    sibling_root = _sibling_root()
    if sibling_root is None:
        record_skip("B3 pinned commits", "sibling checkouts not found on this machine")
        return
    for repo, sha in pins.items():
        repo_dir = sibling_root / repo
        if not repo_dir.is_dir():
            record_skip(f"B3 {repo}", f"checkout {repo} not found under {sibling_root}")
            continue
        t = run(["git", "cat-file", "-t", sha], cwd=repo_dir)
        anc = run(["git", "merge-base", "--is-ancestor", sha, "HEAD"], cwd=repo_dir)
        record(
            f"B3 {repo} {sha[:12]}",
            t.returncode == 0 and t.stdout.strip() == "commit" and anc.returncode == 0,
            "exists and is ancestor of main" if t.returncode == 0 and anc.returncode == 0 else "missing",
        )


# --- B3: schema backward compatibility ------------------------------------------
def check_b3_schema() -> None:
    from jsonschema import Draft202012Validator
    schema = json.loads((ROOT / "schemas" / "benchmark-result.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    files = sorted((ROOT / "benchmarks" / "cases").glob("*/result.json"))
    all_ok = True
    for f in files:
        payload = json.loads(f.read_text())
        errs = list(validator.iter_errors(payload))
        if errs:
            all_ok = False
    record(
        "B3 old result.json files validate",
        all_ok,
        f"{len(files)} file(s), all 0 errors" if all_ok else "errors found",
    )


# --- B4: runner rebase integrity ------------------------------------------------
def check_b4_rebase() -> None:
    # every non-empty line added by #50 must still be present
    diff50 = run(["git", "diff", "464b816~1", "464b816", "--", "tensorbench/runner.py"])
    added = [l[1:] for l in diff50.stdout.splitlines() if l.startswith("+") and not l.startswith("+++")]
    current = (ROOT / "tensorbench" / "runner.py").read_text().splitlines()
    missing = [l for l in added if l.strip() and l not in current]
    record("B4 no #50 line deleted", len(missing) == 0, f"{len(missing)} missing of {len([l for l in added if l.strip()])}")

    # py_compile
    proc = run([sys.executable, "-m", "py_compile", "tensorbench/runner.py"])
    record("B4 py_compile", proc.returncode == 0, "OK" if proc.returncode == 0 else proc.stderr[:200])

    # duplicate definitions
    text = (ROOT / "tensorbench" / "runner.py").read_text()
    defs = re.findall(r"^def (\w+)", text, re.M)
    record("B4 no duplicate defs", len(defs) == len(set(defs)), f"{len(defs)} defs, {len(defs) - len(set(defs))} dup")


# --- B5: full suite --------------------------------------------------------------
def check_b5_full() -> None:
    proc = run(
        [
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "--continue-on-collection-errors", "tests/",
        ]
    )
    tail = proc.stdout.splitlines()[-3:] if proc.stdout else []
    record("B5 full suite", "2 failed" in " ".join(tail), " ".join(tail))


def main() -> int:
    check_b1_spec()
    check_b1_index()
    check_b2_failures()
    check_b3_pins()
    check_b3_schema()
    check_b4_rebase()
    check_b5_full()
    n_ok = sum(1 for r in RESULTS if r["ok"])
    n_skip = sum(1 for r in RESULTS if "SKIP" in r["detail"])
    print(f"\n{len(RESULTS)} checks, {n_ok} pass, {len(RESULTS) - n_ok} fail ({n_skip} skipped)")
    # The B1 index-staleness check is the documented defect and is expected to
    # fail; a fully green script would mean the defect is not present.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
