"""Command-line interface for TensorBench."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .achievement import AchievementInputError, evaluate_file
from .mission_evidence import evaluate_mission_snapshot
from .live_mission import collect_mission_snapshot
from .collect import (
    CollectorError,
    collect_missions,
    parse_mission_ids,
)
from .isolated_runner import IsolatedRunError, run_isolated_tests
from .isolated_evidence import attach_isolated_run_files
from .business_evidence import BusinessEvidenceError, reconcile_file
from .business_pdf_fields import (
    DEFAULT_FIELD_SPECTRUM,
    PdfFieldProposalError,
    field_spectrum_names,
    propose_pdf_fields_file,
    review_pdf_field_proposals,
    approved_pdf_fields_to_document,
)
from .compare import compare_results, load_result
from .contracts import ContractValidationError, validate_file
from .pdf_evidence import PdfEvidenceError, extract_pdf_file
from .publish import (
    PlatformClient,
    build_achievement_evaluation_payload,
    build_capability_delta,
    build_evaluation_payload,
    default_artifact_refs,
)
from .runner import run_benchmark, validate_spec


#: Repository-relative default contract file per kind (only where an unambiguous
#: canonical file exists; every other kind still requires an explicit --input).
DEFAULT_CONTRACT_INPUTS = {
    "status": Path("products") / "STATUS.json",
}

REPO_ROOT = Path(__file__).resolve().parents[1]


def _default_contract_input(kind: str) -> Path | None:
    """Return the canonical in-repository contract file for ``kind``, if one exists."""
    relative = DEFAULT_CONTRACT_INPUTS.get(kind)
    return REPO_ROOT / relative if relative is not None else None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tensorbench")
    parser.add_argument(
        "--version",
        action="version",
        version=f"tensorbench {__version__}",
        help="print the installed TensorBench version and exit",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate", help="validate an evidence, report, asset or status contract JSON file"
    )
    validate_parser.add_argument(
        "--kind", choices=("evidence", "report", "asset", "status"), required=True
    )
    validate_parser.add_argument(
        "--input",
        default=None,
        help="Contract JSON file (defaults to products/STATUS.json for --kind status)",
    )
    validate_parser.add_argument("--output", help="Optional validation-result JSON path")

    spec_parser = subparsers.add_parser(
        "validate-spec", help="validate one benchmark specification against the spec contract"
    )
    spec_parser.add_argument("--spec", required=True, help="Benchmark specification JSON file")
    spec_parser.add_argument("--output", help="Optional validation-result JSON path")

    achievement_parser = subparsers.add_parser(
        "evaluate-work-package", help="evaluate revision-pinned agent work-package evidence"
    )
    achievement_parser.add_argument("--input", required=True, help="Work-package evidence JSON")
    achievement_parser.add_argument("--output", help="Optional evaluation-report JSON path")

    mission_parser = subparsers.add_parser(
        "evaluate-mission-snapshot", help="normalize read-only TensorPlatform/GitHub snapshots and evaluate evidence"
    )
    mission_parser.add_argument("--input", required=True, help="JSON snapshot with mission, pull_request and checks")
    mission_parser.add_argument("--output", help="Optional bundle + evaluation report JSON path")

    collect_parser = subparsers.add_parser(
        "collect-mission", help="fetch one TensorPlatform Mission and its exact-commit GitHub evidence"
    )
    collect_parser.add_argument("--mission-id", type=int, required=True)
    collect_parser.add_argument("--platform-api-base", default=None, help="Defaults to TENSORPLATFORM_API_BASE")
    collect_parser.add_argument("--github-owner", default="cxs503")
    collect_parser.add_argument("--output", help="Optional raw snapshot + evaluation JSON path")

    evidence_parser = subparsers.add_parser(
        "collect", help="collect AE-01 evidence bundles for one or more TensorPlatform Missions"
    )
    evidence_parser.add_argument("--missions", required=True, help="Comma-separated Mission ids, e.g. m20111,m20112")
    evidence_parser.add_argument("--out-dir", default="evidence", help="Bundle output directory (default: evidence)")
    evidence_parser.add_argument(
        "--platform-api-base", default=None,
        help="TensorPlatform base URL; defaults to TENSORPLATFORM_API_BASE then http://127.0.0.1:8010",
    )
    evidence_parser.add_argument("--github-owner", default="cxs503")
    evidence_parser.add_argument("--creds-file", default="/root/.eco_admin_creds.json")
    evidence_parser.add_argument("--github-credentials", default="/root/.git-credentials")
    evidence_parser.add_argument("--max-deliverables", type=int, default=25)
    evidence_parser.add_argument(
        "--no-contents", action="store_true",
        help="Skip deliverable content download; per-file SHA-256 is then recorded as missing",
    )

    reverify_parser = subparsers.add_parser(
        "reverify-tests", help="rerun reviewer-selected tests in a constrained OCI container"
    )
    reverify_parser.add_argument("--checkout", required=True, help="Clean local Git checkout")
    reverify_parser.add_argument("--revision", required=True, help="Expected full Git commit SHA")
    reverify_parser.add_argument("--image", required=True, help="Pre-pulled registry digest or local immutable sha256 image ID")
    reverify_parser.add_argument("--engine", choices=("podman", "docker"), default="podman")
    reverify_parser.add_argument("--timeout", type=int, default=900)
    reverify_parser.add_argument("--memory", default="2g")
    reverify_parser.add_argument("--cpus", default="2")
    reverify_parser.add_argument("--pids-limit", type=int, default=128)
    reverify_parser.add_argument("--output", help="Optional execution report JSON path")
    reverify_parser.add_argument("--log-dir", required=True, help="New or empty directory to retain full stdout/stderr logs")
    reverify_parser.add_argument("test_argv", nargs=argparse.REMAINDER, help="Command argv after --")

    attach_parser = subparsers.add_parser(
        "attach-isolated-run", help="verify and attach isolated execution logs to selected acceptance criteria"
    )
    attach_parser.add_argument("--bundle", required=True, help="Mission evidence bundle JSON")
    attach_parser.add_argument("--report", required=True, help="Isolated execution report JSON")
    attach_parser.add_argument("--test-id", required=True, help="Stable test evidence ID")
    attach_parser.add_argument("--criterion-id", action="append", required=True, help="Acceptance criterion ID; repeat for multiple criteria")
    attach_parser.add_argument("--output", required=True, help="Output evidence bundle JSON")

    business_parser = subparsers.add_parser(
        "reconcile-business", help="reconcile normalized contract/PO/delivery/invoice records"
    )
    business_parser.add_argument("--input", required=True, help="Normalized document bundle JSON")
    business_parser.add_argument("--output", help="Optional validation-report JSON path")
    business_parser.add_argument("--tolerance", default="0.01", help="Decimal currency tolerance")

    pdf_parser = subparsers.add_parser(
        "extract-pdf", help="extract page-addressable PDF text evidence (no OCR)"
    )
    pdf_parser.add_argument("--input", required=True, help="Source PDF file")
    pdf_parser.add_argument("--source-ref", required=True, help="Stable source-system reference")
    pdf_parser.add_argument("--output", help="Optional page-evidence JSON path")
    pdf_parser.add_argument("--max-bytes", type=int, default=50 * 1024 * 1024)
    pdf_parser.add_argument("--max-pages", type=int, default=1000)

    field_parser = subparsers.add_parser(
        "propose-pdf-fields", help="propose labeled business fields from page-addressable PDF text JSON"
    )
    field_parser.add_argument("--input", required=True, help="JSON output from tensorbench extract-pdf")
    field_parser.add_argument(
        "--spectrum",
        default=DEFAULT_FIELD_SPECTRUM,
        choices=list(field_spectrum_names()),
        help="Declared field spectrum to measure the document against",
    )
    field_parser.add_argument("--output", help="Optional field-proposal JSON path")

    review_pdf_parser = subparsers.add_parser(
        "review-pdf-fields", help="record reviewer decisions and emit reconciliation-ready approved fields"
    )
    review_pdf_parser.add_argument("--input", required=True, help="PDF field proposal JSON")
    review_pdf_parser.add_argument("--decisions", required=True, help="JSON array of proposal_id/decision records")
    review_pdf_parser.add_argument("--reviewer", required=True, help="Human reviewer identity")
    review_pdf_parser.add_argument("--document-type", required=True, choices=("contract", "purchase_order", "delivery", "invoice", "payment"))
    review_pdf_parser.add_argument("--doc-id", required=True, help="Stable document ID for reconciliation")
    review_pdf_parser.add_argument("--output", help="Optional reviewed document JSON path")

    achievement_publish = subparsers.add_parser(
        "publish-achievement", help="prepare and optionally submit a human-reviewed agent achievement"
    )
    achievement_publish.add_argument("--report", required=True, help="Evaluator report JSON")
    achievement_publish.add_argument("--mission-id", type=int, required=True)
    achievement_publish.add_argument("--contributor", required=True)
    achievement_publish.add_argument("--reviewer", required=True, help="Independent reviewer identity")
    achievement_publish.add_argument("--grade", choices=("S1", "S2", "S3", "S4", "S5", "S-N"), required=True)
    achievement_publish.add_argument("--e-level", choices=("E1", "E2", "E3", "E4"), required=True)
    achievement_publish.add_argument("--repo")
    achievement_publish.add_argument("--baseline-or-scope")
    achievement_publish.add_argument("--evidence-chain", help="JSON file with theory/code/config/data/report for S2+")
    achievement_publish.add_argument("--api-base")
    achievement_publish.add_argument("--post", action="store_true", help="POST after explicit reviewer inputs (default: dry run)")

    run_parser = subparsers.add_parser("run", help="run one local benchmark spec")
    run_parser.add_argument("--spec", required=True, help="Path to benchmark specification JSON")
    run_parser.add_argument("--output", default="tensorbench-runs", help="Evidence output directory")
    run_parser.add_argument("--project", help="Implementation project name override")
    run_parser.add_argument("--revision", help="Implementation revision override")
    run_parser.add_argument(
        "--repetitions", type=int, help="Override spec.protocol.repetitions"
    )

    compare_parser = subparsers.add_parser(
        "compare", help="compare a candidate result against a baseline result"
    )
    compare_parser.add_argument("--baseline", required=True, help="Baseline *.result.json")
    compare_parser.add_argument("--candidate", required=True, help="Candidate *.result.json")
    compare_parser.add_argument(
        "--min-improvement",
        type=float,
        default=None,
        help="Relative improvement required for verdict=improved (default 0.10)",
    )
    compare_parser.add_argument("--hypothesis", help="Optional hypothesis under test")
    compare_parser.add_argument("--output", help="Write the comparison JSON here")

    publish_parser = subparsers.add_parser(
        "publish", help="turn run results into platform evaluation + capability delta records"
    )
    publish_parser.add_argument("--result", required=True, help="Candidate *.result.json")
    publish_parser.add_argument("--baseline", help="Baseline *.result.json for the comparison")
    publish_parser.add_argument("--mission-id", type=int, required=True)
    publish_parser.add_argument("--contributor", required=True)
    publish_parser.add_argument("--reviewer", required=True)
    publish_parser.add_argument("--repo", default="TensorBench")
    publish_parser.add_argument("--grade", help="Override the derived S grade")
    publish_parser.add_argument("--e-level", help="Override the derived evidence level")
    publish_parser.add_argument("--category", help="Override the derived capability delta category")
    publish_parser.add_argument("--min-improvement", type=float, default=None)
    publish_parser.add_argument("--hypothesis", help="Optional hypothesis under test")
    publish_parser.add_argument("--output", default=None, help="Bundle output directory")
    publish_parser.add_argument(
        "--post", action="store_true", help="POST the evaluation to the platform (default: dry run)"
    )
    publish_parser.add_argument("--api-base", default=None)
    return parser


def _cmd_compare(args: argparse.Namespace) -> int:
    baseline = load_result(args.baseline)
    candidate = load_result(args.candidate)
    comparison = compare_results(
        baseline,
        candidate,
        min_relative_improvement=args.min_improvement,
        hypothesis=args.hypothesis,
    )
    text = json.dumps(comparison, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    result = load_result(args.result)
    result_path = Path(args.result).resolve()
    baseline = load_result(args.baseline) if args.baseline else None
    comparison = None
    if baseline is not None:
        comparison = compare_results(
            baseline,
            result,
            min_relative_improvement=args.min_improvement,
            hypothesis=args.hypothesis,
        )

    output = Path(args.output).resolve() if args.output else result_path.parent
    output.mkdir(parents=True, exist_ok=True)

    comparison_path = None
    if comparison is not None:
        comparison_path = output / f"{result['run_id']}.comparison.json"
        comparison_path.write_text(
            json.dumps(comparison, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    refs = default_artifact_refs(result_path, comparison_path)
    evaluation = build_evaluation_payload(
        result,
        comparison,
        mission_id=args.mission_id,
        contributor=args.contributor,
        reviewer=args.reviewer,
        repo=args.repo,
        grade=args.grade,
        e_level=args.e_level,
        artifact_refs=refs,
    )
    bundle: dict[str, object] = {
        "evaluation": evaluation,
        "comparison": comparison,
        "artifact_refs": refs,
    }
    if comparison is not None:
        bundle["capability_delta"] = build_capability_delta(
            comparison,
            category=args.category,
            artifacts=[f"{r['path']}#sha256={r['sha256']}" for r in refs],
            result=result,
        )

    bundle_path = output / f"{result['run_id']}.publish.json"
    bundle_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"tensorbench: wrote {bundle_path}", file=sys.stderr)

    if not args.post:
        print(json.dumps(bundle["evaluation"], indent=2, ensure_ascii=False))
        return 0

    client = PlatformClient(args.api_base)
    client.login()
    posted = client.post_evaluation(bundle["evaluation"])
    print(json.dumps({"post": posted}, indent=2, ensure_ascii=False))
    if posted["status"] != 200:
        return 1
    evaluation_id = (posted.get("data") or {}).get("evaluation_id")
    if evaluation_id:
        fetched = client.get_evaluation(str(evaluation_id))
        print(json.dumps({"verified": fetched}, indent=2, ensure_ascii=False))
    return 0



def _cmd_publish_achievement(args: argparse.Namespace) -> int:
    report_path = Path(args.report).resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    chain = json.loads(Path(args.evidence_chain).read_text(encoding="utf-8")) if args.evidence_chain else None
    payload = build_achievement_evaluation_payload(
        report,
        mission_id=args.mission_id,
        contributor=args.contributor,
        reviewer=args.reviewer,
        grade=args.grade,
        e_level=args.e_level,
        report_path=report_path,
        repo=args.repo,
        baseline_or_scope=args.baseline_or_scope,
        evidence_chain=chain,
    )
    if not args.post:
        print(json.dumps({"evaluation": payload, "mode": "dry_run"}, indent=2, ensure_ascii=False))
        return 0
    client = PlatformClient(args.api_base)
    client.login()
    posted = client.post_evaluation(payload)
    print(json.dumps({"post": posted}, indent=2, ensure_ascii=False))
    if posted["status"] != 200:
        return 1
    evaluation_id = (posted.get("data") or {}).get("evaluation_id")
    if evaluation_id:
        print(json.dumps({"verified": client.get_evaluation(str(evaluation_id))}, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "evaluate-work-package":
        try:
            result = evaluate_file(args.input)
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["overall_status"] == "passed" else 1
        except (OSError, json.JSONDecodeError, AchievementInputError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "evaluate-mission-snapshot":
        try:
            snapshot = json.loads(Path(args.input).read_text(encoding="utf-8"))
            result = evaluate_mission_snapshot(snapshot)
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["report"]["overall_status"] == "passed" else 1
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "reverify-tests":
        try:
            command = list(args.test_argv)
            if command and command[0] == "--":
                command = command[1:]
            report = run_isolated_tests(
                checkout_path=args.checkout,
                expected_revision=args.revision,
                image=args.image,
                command=command,
                log_dir=args.log_dir,
                engine=args.engine,
                timeout_seconds=args.timeout,
                memory_limit=args.memory,
                cpu_limit=args.cpus,
                pids_limit=args.pids_limit,
            )
            rendered = json.dumps(report, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if report["status"] == "passed" else 1
        except (OSError, ValueError, IsolatedRunError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "attach-isolated-run":
        try:
            result = attach_isolated_run_files(
                args.bundle, args.report, test_id=args.test_id,
                criterion_ids=args.criterion_id, output_path=args.output,
            )
            print(json.dumps({"output": args.output, "tests": len(result["tests"]), "artifacts": len(result["artifacts"])}, indent=2))
            return 0
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "collect":
        try:
            summary = collect_missions(
                parse_mission_ids(args.missions),
                out_dir=args.out_dir,
                platform_api_base=args.platform_api_base,
                github_owner=args.github_owner,
                creds_file=args.creds_file,
                github_credentials=args.github_credentials,
                max_deliverables=args.max_deliverables,
                fetch_contents=not args.no_contents,
            )
        except (CollectorError, OSError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2
        for item in summary["missions"]:
            if item["status"] == "error":
                print(f"tensorbench: mission m{item['mission_id']}: {item['error']}", file=sys.stderr)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 2 if summary["failed"] else 0

    if args.command == "collect-mission":
        try:
            import os
            api_base = args.platform_api_base or os.environ.get("TENSORPLATFORM_API_BASE")
            if not api_base:
                raise AchievementInputError("set --platform-api-base or TENSORPLATFORM_API_BASE")
            snapshot = collect_mission_snapshot(
                platform_api_base=api_base,
                mission_id=args.mission_id,
                github_owner=args.github_owner,
                platform_token=os.environ.get("TENSORPLATFORM_TOKEN"),
                github_token=os.environ.get("GITHUB_TOKEN"),
            )
            result = evaluate_mission_snapshot(snapshot)
            output = {"snapshot": snapshot, **result}
            rendered = json.dumps(output, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["report"]["overall_status"] == "passed" else 1
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "publish-achievement":
        try:
            return _cmd_publish_achievement(args)
        except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "reconcile-business":
        try:
            result = reconcile_file(args.input, tolerance=args.tolerance)
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["overall_status"] == "passed" else 1
        except (OSError, json.JSONDecodeError, BusinessEvidenceError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "propose-pdf-fields":
        try:
            result = propose_pdf_fields_file(args.input, spectrum=args.spectrum)
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["status"] == "needs_review" else 1
        except (OSError, PdfFieldProposalError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "review-pdf-fields":
        try:
            proposals = json.loads(Path(args.input).read_text(encoding="utf-8"))
            decisions = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
            reviewed = review_pdf_field_proposals(proposals, decisions, reviewer=args.reviewer)
            document = approved_pdf_fields_to_document(
                reviewed, document_type=args.document_type, doc_id=args.doc_id
            ) if reviewed["status"] == "reviewed" else None
            result = {"review": reviewed, "normalized_document": document}
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if document is not None else 1
        except (OSError, json.JSONDecodeError, PdfFieldProposalError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "extract-pdf":
        try:
            result = extract_pdf_file(
                args.input, source_ref=args.source_ref,
                max_bytes=args.max_bytes, max_pages=args.max_pages,
            )
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["status"] == "complete" else 1
        except (OSError, PdfEvidenceError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "validate":
        source = args.input or _default_contract_input(args.kind)
        if source is None:
            print(
                f"tensorbench: error: --input is required for --kind {args.kind}",
                file=sys.stderr,
            )
            return 2
        try:
            result = validate_file(args.kind, source)
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if result["status"] == "valid" else 1
        except (OSError, json.JSONDecodeError, ContractValidationError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "validate-spec":
        spec_path = Path(args.spec)
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
            validate_spec(spec)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            result = {"valid": False, "spec": str(spec_path), "errors": [str(exc)]}
            rendered = json.dumps(result, indent=2, ensure_ascii=False)
            if args.output:
                Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 1
        declared = spec.get("metrics") or []
        criteria = (spec.get("acceptance") or {}).get("criteria") or []
        result = {
            "valid": True,
            "spec": str(spec_path),
            "benchmark_id": (spec.get("benchmark") or {}).get("benchmark_id"),
            "status": (spec.get("benchmark") or {}).get("status"),
            "metrics_declared": len(declared),
            "criteria_declared": len(criteria),
            "errors": [],
        }
        rendered = json.dumps(result, indent=2, ensure_ascii=False)
        if args.output:
            Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0

    if args.command == "run":
        spec_path = Path(args.spec).resolve()
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
            result = run_benchmark(
                spec,
                args.output,
                implementation_project=args.project,
                implementation_revision=args.revision,
                repetitions=args.repetitions,
            )
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["execution"]["status"] == "success" else 1

    if args.command == "compare":
        try:
            return _cmd_compare(args)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    if args.command == "publish":
        try:
            return _cmd_publish(args)
        except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as exc:
            print(f"tensorbench: error: {exc}", file=sys.stderr)
            return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())