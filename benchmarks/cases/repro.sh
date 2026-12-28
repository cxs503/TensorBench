#!/bin/bash
# Reproduction script for KPI-BENCH-10: SUBOFF/DTMB5415/KVLCC2 resistance benchmarks
# Usage: bash benchmarks/cases/repro.sh
#
# This script runs all three benchmark cases and produces result JSON files
# in tensorbench-runs/<case>/ directories.  For each case it also evaluates the
# relative error of Ct against the experimental reference declared in the spec
# (acceptance.reference: Ct_exp, tolerance_pct), prints PASS / honest-FAIL and
# writes benchmarks/cases/<case>/verdict.json.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

echo "=== KPI-BENCH-10: Resistance Benchmark Reproduction ==="
echo "Repository: $REPO_ROOT"
echo "Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo ""

CASES="suboff dtmb5415 kvlcc2"

for case in $CASES; do
    echo "--- Running $case ---"
    python3 -c "
from tensorbench.cli import main
import sys
sys.argv = ['tensorbench', 'run', '--spec', 'benchmarks/cases/$case/spec.json', '--output', 'tensorbench-runs/$case']
main()
" 2>/dev/null | CASE_ID="$case" python3 -c '
import json, os, sys
case = os.environ["CASE_ID"]
data = json.load(sys.stdin)
spec = json.load(open(f"benchmarks/cases/{case}/spec.json"))
ref = spec["acceptance"]["reference"]
ct_exp = ref["Ct_exp"]
tol_pct = ref["tolerance_pct"]
ct = next(m["value"] for m in data["metrics"] if m["name"] == "Ct")
fn = next(m["value"] for m in data["metrics"] if m["name"] == "Fn")
rel = (ct - ct_exp) / ct_exp
verdict = "PASS" if abs(rel) <= tol_pct / 100.0 else "honest-FAIL"
ct_criterion = next(c for c in spec["acceptance"]["criteria"] if c["metric"] == "Ct")
record = {
    "case": case,
    "metric": "Ct",
    "ct_exp": ct_exp,
    "ct_got": ct,
    "rel_error": rel,
    "tolerance": tol_pct / 100.0,
    "tolerance_pct": tol_pct,
    "ct_threshold": ct_criterion["threshold"],
    "verdict": verdict,
    "spec_status": data.get("acceptance", {}).get("status", "unknown"),
    "source": ref["source"],
    "generated_by": "bash benchmarks/cases/repro.sh",
}
with open(f"benchmarks/cases/{case}/verdict.json", "w", encoding="utf-8") as handle:
    json.dump(record, handle, indent=2)
    handle.write("\n")
status = record["spec_status"]
print(
    f"  Ct={ct:.6e}, Fn={fn:.4f}, rel_error={rel * 100:+.2f}%, "
    f"spec_status={status}, verdict={verdict}"
)
'
    echo ""
done

echo "=== Results Summary ==="
echo "Results stored in: tensorbench-runs/<case>/*.result.json"
echo "Per-case verdicts: benchmarks/cases/<case>/verdict.json"
echo ""
echo "To compare with experimental values:"
echo "  python3 benchmarks/cases/compare_results.py"
