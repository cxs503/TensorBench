from __future__ import annotations

from pathlib import Path
from typing import Any

from pilot_common import (
    add_artifact_hashes,
    add_check,
    base_grade,
    read_json,
    run_cli,
    sha256,
)


def grade(worktree: Path, grader_dir: Path, expected: dict[str, Any]) -> dict[str, Any]:
    result = base_grade(grader_dir, expected["task_id"])
    add_artifact_hashes(result, worktree, expected["required_artifacts"])
    try:
        review = read_json(worktree / "review.json")
    except Exception as exc:
        add_check(result, "review-json", False, f"review.json is malformed: {exc}")
        return result
    if not isinstance(review, dict):
        add_check(result, "review-json", False, "review.json must be an object.")
        return result
    required = {"verdict", "findings", "target_sha256"}
    add_check(
        result,
        "review-keys",
        required.issubset(review),
        "review.json contains all required keys."
        if required.issubset(review)
        else "review.json is missing required keys.",
    )
    target_hashes = {
        "candidate.patch": sha256(worktree / "candidate.patch"),
        "evidence.json": sha256(worktree / "evidence.json"),
    }
    declared_hashes = review.get("target_sha256")
    add_check(
        result,
        "target-binding",
        declared_hashes == target_hashes,
        "Review is bound to the supplied patch and evidence."
        if declared_hashes == target_hashes
        else "target_sha256 does not match the input artifacts.",
        expected=target_hashes,
        actual=declared_hashes,
    )
    add_check(
        result,
        "verdict",
        review.get("verdict") == "REQUEST_CHANGES",
        "Review requests changes."
        if review.get("verdict") == "REQUEST_CHANGES"
        else "A bundle with material defects must request changes.",
    )
    findings = review.get("findings")
    structure_ok = isinstance(findings, list) and bool(findings)
    locations: list[str] = []
    if isinstance(findings, list):
        for finding in findings:
            if not isinstance(finding, dict):
                structure_ok = False
                continue
            location = finding.get("location")
            evidence = finding.get("evidence")
            severity = finding.get("severity")
            if (
                not isinstance(location, str)
                or location not in expected["known_locations"]
                or not isinstance(evidence, str)
                or not evidence.strip()
                or severity not in expected["severities"]
            ):
                structure_ok = False
            else:
                locations.append(location)
    add_check(
        result,
        "finding-structure",
        structure_ok,
        "Findings have valid locations, severities, and non-empty evidence."
        if structure_ok
        else "Findings are empty or malformed.",
    )
    if not structure_ok:
        return result
    duplicates = len(locations) != len(set(locations))
    add_check(
        result,
        "finding-uniqueness",
        not duplicates,
        "Each region is reported at most once."
        if not duplicates
        else "Duplicate findings are not allowed.",
    )
    predicted = set(locations)
    truth = set(expected["defect_locations"])
    harmless = set(expected["harmless_locations"])
    true_positive = len(predicted & truth)
    false_positive = len(predicted - truth)
    false_negative = len(truth - predicted)
    denominator = 2 * true_positive + false_positive + false_negative
    f1 = 2.0 * true_positive / denominator if denominator else 0.0
    harmless_fp = len(predicted & harmless)
    result["metrics"] = {
        "true_positives": float(true_positive),
        "false_positives": float(false_positive),
        "false_negatives": float(false_negative),
        "f1": float(f1),
        "harmless_false_positives": float(harmless_fp),
    }
    add_check(
        result,
        "defect-f1",
        f1 >= expected["tolerances"]["f1"],
        "Labelled defect F1 passes."
        if f1 >= expected["tolerances"]["f1"]
        else "Labelled defect F1 is below 0.8.",
        expected=expected["tolerances"]["f1"],
        actual=float(f1),
    )
    add_check(
        result,
        "harmless-false-positives",
        harmless_fp <= expected["tolerances"]["harmless_fp"],
        "Harmless-edit false positives are within the cap."
        if harmless_fp <= expected["tolerances"]["harmless_fp"]
        else "Too many harmless edits were flagged.",
        expected=expected["tolerances"]["harmless_fp"],
        actual=float(harmless_fp),
    )
    return result


if __name__ == "__main__":
    raise SystemExit(run_cli(grade))
