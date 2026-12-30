"""Validate engineering maturity ledgers, defects, rounds, and evidence digests."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENGINEERING_DIR = ROOT / "engineering"
DEFAULT_SCHEMA_DIR = ROOT / "schemas"
LEVELS = ("L0", "L1", "L2", "L3", "L4", "L5")
SCHEMA_FILES = {
    "ledger": "maturity_ledger.schema.json",
    "defect": "engineering_defect.schema.json",
    "round": "engineering_round.schema.json",
}
PERCENTAGE_COMPLETION = re.compile(
    r"(?i)(?:完成|完成度|completion|complete|completed)\s*(?:率|比例|百分比)?\s*[:：=]?\s*\d+(?:\.\d+)?\s*%"
    r"|\d+(?:\.\d+)?\s*%\s*(?:完成|complete|completed)"
)
LEVEL_REDEFINITION = re.compile(
    r"(?<![A-Za-z0-9_])[\"']?(L[0-5])[\"']?\s*[:：=]"
    r"|^\s*(?:#{1,6}\s+|[-*+]\s+)?(L[0-5])\s*(?:—|–|:)"
    r"|\b(L[0-5])\s+(?:means|is defined as)\b"
    r"|^\s*\|\s*(L[0-5])\s*\|",
    re.IGNORECASE | re.MULTILINE,
)


class ValidationReport(list[str]):
    """List-compatible validation errors with separately counted warnings."""

    def __init__(self, errors: Iterable[str] = (), warnings: Iterable[str] = ()):
        super().__init__(errors)
        self.warnings = list(warnings)

    @property
    def error_count(self) -> int:
        return len(self)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_schemas(schema_dir: Path = DEFAULT_SCHEMA_DIR) -> dict[str, dict[str, Any]]:
    """Load and meta-validate the three draft 2020-12 schemas."""
    schemas: dict[str, dict[str, Any]] = {}
    for name, filename in SCHEMA_FILES.items():
        schema = _load_json(schema_dir / filename)
        Draft202012Validator.check_schema(schema)
        schemas[name] = schema
    return schemas


def _schema_errors(instance: Any, schema: dict[str, Any], label: str) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    return [f"{label}: {error.json_path}: {error.message}" for error in validator.iter_errors(instance)]


def _repo_roots_from_env() -> dict[str, Path]:
    raw = os.environ.get("TENSORBENCH_REPO_ROOTS")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("TENSORBENCH_REPO_ROOTS must be a JSON object of repo-to-path mappings") from exc
    if not isinstance(value, dict):
        raise ValueError("TENSORBENCH_REPO_ROOTS must be a JSON object")
    return {str(repo): Path(path) for repo, path in value.items()}


def resolve_repo_root(repo: str, repo_roots: dict[str, Path] | None = None) -> Path | None:
    """Resolve a repository without embedding a machine-specific path in the ledger."""
    roots = dict(_repo_roots_from_env())
    if repo_roots:
        roots.update({str(key): Path(value) for key, value in repo_roots.items()})
    if repo in roots:
        return roots[repo]
    if repo in {ROOT.name, "TensorBench"}:
        return ROOT
    for env_name in ("TENSORBENCH_ECOSYSTEM_ROOT", "TENSOR_ECOSYSTEM_ROOT"):
        raw = os.environ.get(env_name)
        if raw:
            return Path(raw) / repo
    for candidate in (ROOT.parent / repo, Path.home() / "tensor-ecosystem" / repo, ROOT / repo):
        if candidate.is_dir():
            return candidate
    return None


def _evidence_path(evidence: dict[str, Any], repo_roots: dict[str, Path] | None) -> Path | None:
    if "path" not in evidence:
        return None
    rel = Path(evidence["path"])
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("evidence path must be repository-relative and may not contain '..'")
    root = resolve_repo_root(str(evidence.get("repo", "")), repo_roots)
    if root is None:
        raise ValueError(f"cannot locate repository {evidence.get('repo')!r}")
    return root / rel


def _committed_evidence_bytes(
    path: Path,
    evidence: dict[str, Any],
    repo_roots: dict[str, Path] | None,
    warnings: list[str],
    label: str,
) -> bytes | None:
    commit = evidence.get("commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", commit):
        return None
    repo = evidence.get("repo") or evidence.get("repository")
    root = resolve_repo_root(str(repo or ""), repo_roots)
    if root is None:
        return None
    try:
        relative = path.relative_to(root)
    except ValueError:
        return None
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "show", f"{commit}:{relative.as_posix()}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError:
        completed = None
    if completed is not None and completed.returncode == 0:
        return completed.stdout
    warnings.append(
        f"{label}: unverifiable locally: committed evidence {commit} for {evidence.get('path')} is unavailable"
    )
    return None


def _check_evidence(
    evidence: Any,
    label: str,
    repo_roots: dict[str, Path] | None,
    errors: list[str],
    warnings: list[str],
    default_repo: str | None = None,
) -> Path | None:
    if not isinstance(evidence, dict):
        errors.append(f"{label}: evidence must be an object")
        return None
    repo = evidence.get("repo") or evidence.get("repository") or default_repo
    digest = evidence.get("sha256")
    if not isinstance(repo, str) or not repo:
        errors.append(f"{label}: evidence.repo is required")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        errors.append(f"{label}: evidence.sha256 must be a 64-character hexadecimal digest")
    if "path" not in evidence and "url" not in evidence:
        errors.append(f"{label}: evidence requires path or url")
        return None
    if "path" not in evidence:
        return None
    rel = Path(evidence["path"])
    if rel.is_absolute() or ".." in rel.parts:
        errors.append(f"{label}: evidence path must be repository-relative and may not contain '..'")
        return None
    root = resolve_repo_root(str(repo or ""), repo_roots)
    if root is None or not root.is_dir():
        warnings.append(f"{label}: unverifiable locally: repository {repo!r} is not available")
        return None
    path = root / rel
    commit = evidence.get("commit")
    if isinstance(commit, str) and re.fullmatch(r"[a-fA-F0-9]{40}", commit):
        data = _committed_evidence_bytes(path, {**evidence, "repo": repo}, repo_roots, warnings, label)
        if data is None:
            return None
    else:
        if not path.is_file():
            errors.append(f"{label}: evidence file does not exist: {evidence.get('path')}")
            return None
        data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual.lower() != str(digest).lower():
        errors.append(
            f"{label}: sha256 mismatch for {evidence.get('path')}: expected {digest}, got {actual}"
        )
    return path


def _check_evidence_list(
    evidence: Any,
    label: str,
    repo_roots: dict[str, Path] | None,
    errors: list[str],
    warnings: list[str],
    default_repo: str | None = None,
) -> list[Path]:
    if isinstance(evidence, dict):
        evidence = [evidence]
    if isinstance(evidence, str):
        return []
    if not isinstance(evidence, list):
        errors.append(f"{label}: evidence must be an array or object")
        return []
    paths: list[Path] = []
    for index, item in enumerate(evidence):
        if isinstance(item, str):
            continue
        path = _check_evidence(item, f"{label}[{index}]", repo_roots, errors, warnings, default_repo)
        if path is not None:
            paths.append(path)
    return paths


def _check_gap_evidence_list(
    evidence: Any,
    label: str,
    repo_roots: dict[str, Path] | None,
    errors: list[str],
    warnings: list[str],
    default_repo: str | None,
) -> None:
    if isinstance(evidence, dict):
        evidence = [evidence]
    if not isinstance(evidence, list):
        errors.append(f"{label}: gap evidence must be an array or object")
        return
    for index, item in enumerate(evidence):
        if not isinstance(item, dict):
            errors.append(f"{label}[{index}]: gap evidence must be an object")
            continue
        if item.get("observation") and not any(key in item for key in ("sha256", "path", "url")):
            continue
        _check_evidence(item, f"{label}[{index}]", repo_roots, errors, warnings, default_repo)


def _percentage_errors(engineering_dir: Path) -> list[str]:
    errors: list[str] = []
    for path in sorted(engineering_dir.rglob("*")):
        if not path.is_file() or path.suffix not in {".md", ".json"}:
            continue
        text = path.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), start=1):
            match = PERCENTAGE_COMPLETION.search(line)
            if match:
                errors.append(
                    f"{path}:{line_number}:{match.start() + 1}: "
                    f"repository-level percentage completion rhetoric: {match.group(0)!r}"
                )
    return errors


def _discover_defects(engineering_dir: Path) -> list[Path]:
    return sorted(engineering_dir.rglob("defects.json"))


def _discover_rounds(engineering_dir: Path) -> list[Path]:
    return sorted(engineering_dir.rglob("ROUND_*.json"))


def _discover_baselines(engineering_dir: Path) -> list[Path]:
    return sorted(engineering_dir.glob("*/baseline.json"))


def _level_redefinition_errors(engineering_dir: Path) -> list[str]:
    errors: list[str] = []
    if not engineering_dir.is_dir():
        return errors
    scenario_dirs = sorted(path for path in engineering_dir.iterdir() if path.is_dir())
    for scenario_dir in scenario_dirs:
        for path in sorted(scenario_dir.rglob("*")):
            if not path.is_file() or path.suffix not in {".md", ".json"}:
                continue
            for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if LEVEL_REDEFINITION.search(line):
                    errors.append(
                        f"{path}:{line_number}: card-local maturity level redefinition; reference MATURITY.md"
                    )
    return errors


def _baseline_registration_errors(ledger_path: Path, engineering_dir: Path) -> list[str]:
    errors: list[str] = []
    try:
        ledger = _load_json(ledger_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{ledger_path}: cannot read ledger for scenario baseline registration: {exc}"]
    entries = ledger.get("entries", []) if isinstance(ledger, dict) else []
    if not isinstance(entries, list):
        return [f"{ledger_path}: entries must be an array"]

    by_id: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            by_id.setdefault(entry["id"], []).append(entry)

    seen_baseline_ids: set[str] = set()
    for path in _discover_baselines(engineering_dir):
        try:
            baseline = _load_json(path)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: cannot read scenario baseline: {exc}")
            continue
        if not isinstance(baseline, dict):
            errors.append(f"{path}: scenario baseline must be an object")
            continue
        scenario = baseline.get("scenario") or path.parent.name
        baseline_entries = baseline.get("entries")
        if not isinstance(baseline_entries, list):
            errors.append(f"{path}: entries must be an array")
            continue
        for index, entry in enumerate(baseline_entries):
            label = f"{path}:entries[{index}]"
            if not isinstance(entry, dict):
                errors.append(f"{label}: baseline entry must be an object")
                continue
            entry_id = entry.get("id")
            if not isinstance(entry_id, str) or not entry_id:
                errors.append(f"{label}: baseline entry requires a stable id")
                continue
            if entry_id in seen_baseline_ids:
                errors.append(f"{label}: duplicate scenario baseline id {entry_id!r}")
            seen_baseline_ids.add(entry_id)
            matches = by_id.get(entry_id, [])
            if not matches:
                errors.append(f"{label}: missing ledger entry {entry_id!r}")
                continue
            if len(matches) != 1:
                errors.append(f"{label}: expected exactly one ledger entry {entry_id!r}, found {len(matches)}")
                continue
            registered = matches[0]
            expected = {
                "scenario": scenario,
                "solver": entry.get("solver"),
                "capability": entry.get("capability"),
                "condition": entry.get("condition"),
                "level": entry.get("level"),
                "evidence": entry.get("evidence", []),
            }
            for field, value in expected.items():
                if registered.get(field) != value:
                    errors.append(f"{label}: ledger entry {entry_id!r} has mismatched {field}")
            if "verified_by" not in registered or registered["verified_by"] is not None:
                errors.append(f"{label}: ledger entry {entry_id!r} must have verified_by: null")
            if registered.get("status") != "claimed":
                errors.append(f"{label}: ledger entry {entry_id!r} must have status: claimed")
    return errors


def validate_scenario_baselines(
    ledger_path: Path = DEFAULT_ENGINEERING_DIR / "maturity_ledger.json",
    engineering_dir: Path = DEFAULT_ENGINEERING_DIR,
) -> list[str]:
    """Validate canonical-rubric references and one-to-one baseline registration."""
    return _level_redefinition_errors(engineering_dir) + _baseline_registration_errors(
        ledger_path, engineering_dir
    )


def _validate_defects(
    paths: Iterable[Path],
    schema: dict[str, Any],
    repo_roots: dict[str, Path] | None,
    errors: list[str],
    warnings: list[str],
) -> int:
    count = 0
    seen: set[str] = set()
    for path in paths:
        data = _load_json(path)
        errors.extend(_schema_errors(data, schema, str(path)))
        defects = data.get("defects", []) if isinstance(data, dict) else []
        if not isinstance(defects, list):
            continue
        for index, defect in enumerate(defects):
            count += 1
            label = f"{path}:defects[{index}]"
            if not isinstance(defect, dict):
                continue
            defect_id = defect.get("id")
            if isinstance(defect_id, str):
                if defect_id in seen:
                    errors.append(f"{label}: duplicate defect id {defect_id!r}")
                seen.add(defect_id)
            _check_evidence_list(
                defect.get("evidence", []), f"{label}.evidence", repo_roots, errors, warnings
            )
            if defect.get("status") != "closed":
                continue
            closure = defect.get("closure")
            if not isinstance(closure, dict):
                errors.append(f"{label}: closed defect requires closure with a verification verdict")
                continue
            verdict_path = _check_evidence(
                closure.get("verdict"), f"{label}.closure.verdict", repo_roots, errors, warnings
            )
            if verdict_path is None:
                errors.append(f"{label}: closed defect has no corresponding verification verdict file")
                continue
            try:
                verdict = _load_json(verdict_path)
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"{label}: verification verdict is not readable JSON: {exc}")
                continue
            if not isinstance(verdict, dict) or verdict.get("verdict") != "PASS":
                errors.append(f"{label}: closed defect requires a verification verdict of PASS")
    return count


def _validate_rounds(
    paths: Iterable[Path],
    schema: dict[str, Any],
    repo_roots: dict[str, Path] | None,
    errors: list[str],
    warnings: list[str],
) -> int:
    count = 0
    seen: set[tuple[str, int]] = set()
    for path in paths:
        data = _load_json(path)
        count += 1
        errors.extend(_schema_errors(data, schema, str(path)))
        if not isinstance(data, dict):
            continue
        key = (str(data.get("scenario")), data.get("round"))
        if key in seen:
            errors.append(f"{path}: duplicate round {key[0]} r{key[1]}")
        seen.add(key)
        _check_evidence_list(
            data.get("evidence", []), f"{path}.evidence", repo_roots, errors, warnings
        )
        if data.get("status") == "closed" and not data.get("closed_at"):
            errors.append(f"{path}: closed round requires closed_at")
        if data.get("verdict") == "PASS" and not data.get("evidence"):
            errors.append(f"{path}: PASS round requires verification evidence")
    return count


def validate(
    ledger_path: Path = DEFAULT_ENGINEERING_DIR / "maturity_ledger.json",
    engineering_dir: Path = DEFAULT_ENGINEERING_DIR,
    schema_dir: Path = DEFAULT_SCHEMA_DIR,
    repo_roots: dict[str, Path] | None = None,
) -> ValidationReport:
    """Return list-compatible errors plus separately counted local-verification warnings."""
    errors: list[str] = []
    warnings: list[str] = []
    schemas = load_schemas(schema_dir)
    if not ledger_path.is_file():
        errors.append(f"ledger does not exist: {ledger_path}")
        ledger = None
    else:
        ledger = _load_json(ledger_path)
        errors.extend(_schema_errors(ledger, schemas["ledger"], str(ledger_path)))

    entries = ledger.get("entries", []) if isinstance(ledger, dict) else []
    if isinstance(entries, list):
        seen: set[str] = set()
        for index, entry in enumerate(entries):
            label = f"{ledger_path}:entries[{index}]"
            if not isinstance(entry, dict):
                continue
            entry_id = entry.get("id")
            if isinstance(entry_id, str):
                if entry_id in seen:
                    errors.append(f"{label}: duplicate entry id {entry_id!r}")
                seen.add(entry_id)
            level = entry.get("level")
            evidence = entry.get("evidence", [])
            if level is None:
                _check_gap_evidence_list(
                    evidence, f"{label}.evidence", repo_roots, errors, warnings, entry.get("repo")
                )
            else:
                if level in {"L2", "L3", "L4", "L5"} and not evidence:
                    errors.append(f"{label}: {level} requires evidence")
                if level in {"L3", "L4", "L5"} and not entry.get("verified_by"):
                    errors.append(
                        f"{label}: {level} requires verified_by; unverified entries may not exceed L2"
                    )
                _check_evidence_list(
                    evidence, f"{label}.evidence", repo_roots, errors, warnings, entry.get("repo")
                )
            if entry.get("status") == "verified":
                if not entry.get("verified_by"):
                    errors.append(f"{label}: verified entry requires verified_by")
                if not entry.get("verified_at"):
                    errors.append(f"{label}: verified entry requires verified_at")

    errors.extend(validate_scenario_baselines(ledger_path, engineering_dir))
    defect_paths = _discover_defects(engineering_dir)
    round_paths = _discover_rounds(engineering_dir)
    _validate_defects(defect_paths, schemas["defect"], repo_roots, errors, warnings)
    _validate_rounds(round_paths, schemas["round"], repo_roots, errors, warnings)
    errors.extend(_percentage_errors(engineering_dir))
    return ValidationReport(errors, warnings)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate_parser = subparsers.add_parser("validate", help="validate schemas, evidence, and acceptance rules")
    validate_parser.add_argument("--ledger", type=Path, default=DEFAULT_ENGINEERING_DIR / "maturity_ledger.json")
    validate_parser.add_argument("--engineering-dir", type=Path, default=DEFAULT_ENGINEERING_DIR)
    validate_parser.add_argument("--schema-dir", type=Path, default=DEFAULT_SCHEMA_DIR)
    validate_parser.add_argument(
        "--repo-root",
        action="append",
        default=[],
        metavar="REPO=PATH",
        help="explicit repository root mapping; may be repeated",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    repo_roots: dict[str, Path] = {}
    for item in args.repo_root:
        if "=" not in item:
            print(f"invalid --repo-root {item!r}; expected REPO=PATH", file=sys.stderr)
            return 2
        repo, raw_path = item.split("=", 1)
        repo_roots[repo] = Path(raw_path)
    report = validate(args.ledger, args.engineering_dir, args.schema_dir, repo_roots)
    for warning in report.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if report:
        for error in report:
            print(f"ERROR: {error}", file=sys.stderr)
        print(
            f"validation failed with {report.error_count} error(s) and {report.warning_count} warning(s)",
            file=sys.stderr,
        )
        return 1
    print(
        "validation passed: schemas, ledger, scenario baselines, evidence digests, defects, rounds, and wording "
        f"(0 error(s), {report.warning_count} warning(s))"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
