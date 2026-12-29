# TP-CI-ARCH-MATRIX — two-architecture CI matrix case

Anchor `W1P-AG-10S` (agenda item AG-10 of the sibling TensorPhysics research agenda,
case `TP-CI-ARCH-MATRIX`). Lifecycle status: **experimental** — real CI evidence from
TensorPhysics `main` is registered (run `52408478767`, head `32dd33c019661dd6125638ae058a1bbfa3b9c5e3`,
2026-12-28T23:28:15Z, conclusion `failure`), the workload has been executed once and the
case is **FAIL** on `architectures_green` (0 < 2) and `repositories_green` (0 < 3) because
only TensorPhysics has CI legs and every leg reports `tests_green=false` (pre-existing
unrelated failures on TensorPhysics `main`). `kernel_path_asserted` (1.0) and
`case_index_complete` (1.0) pass.

## What the case asserts

1. Three sibling repositories (`TensorPhysics`, `TensorLBM`, `TensorFEM`) each run their
   core test suite on one pinned commit under at least two instruction-set architectures.
2. On each architecture a compile-time probe asserts that the intended vectorised or
   hand-written kernel path is actually taken; a silent scalar fallback does not satisfy
   the assertion, even if the evidence records the fallback as "expected".
3. The generated case index (`benchmarks/cases/index.json`) lists every case under
   `benchmarks/cases/` with its anchor and status.

Metrics (see `spec.json#metrics`): `architectures_green`, `kernel_path_asserted`,
`repositories_green`, `case_index_complete`.

## Evidence source and provenance

The evidence is the real per-leg `ci_evidence.json` artifact from the TensorPhysics
`tests.yml` two-architecture matrix (x86-64 py3.10/3.11/3.12 + arm64 py3.11), produced by
`scripts/ci_evidence.py` on each leg and uploaded with `if: always()`. The four artifacts
of run `52408478767` (head `32dd33c0`, 2026-12-28T23:28:15Z) were downloaded from GitHub
Actions and stored byte-for-byte unchanged under `evidence/legs/`; per-artifact ids,
sizes, expiry dates and per-leg sha256 are recorded in `pinned.json`.

## Evidence contract — `ci_evidence.json`

The evidence file is one JSON object:

```json
{
  "schema_version": "1.0.0",
  "records": [
    {
      "repo": "TensorPhysics",
      "commit": "<hexadecimal revision, identical for all legs of one repository>",
      "arch": "x86-64",
      "tests_green": true,
      "label": "run",
      "kernel_path_probe": {"<kernel name>": "<path actually taken>"},
      "kernel_path_expected": {"<kernel name>": "<path that must be taken>"},
      "workflow": "optional workflow file name"
    }
  ]
}
```

Rules enforced by `workload.py`:

- `repo`, `commit`, `arch`, `tests_green`, `label`, `kernel_path_probe` and
  `kernel_path_expected` are required; `commit` is a 7–64 character hexadecimal revision.
- `label` is `run` (tests executed) or `compile-only` (build/emulation leg proving
  compilation only). A `compile-only` leg never counts towards `architectures_green` or
  `repositories_green`.
- `kernel_path_probe` and `kernel_path_expected` are non-empty objects with the same keys;
  the value of every probe must equal its expected value and must not contain any token
  from `spec.json#workload.configuration.fallback_path_tokens` (for example `scalar`).
- One leg per `(repo, arch)` pair; duplicate legs are a structural error.
- A repository whose legs report more than one commit contributes no green leg, so an
  architecture is only counted when every required repository is green at one pinned
  commit.

### Merge rule (per-leg artifacts → one record per `(repo, arch)`)

The four per-leg artifacts are merged into `evidence/ci_evidence.json` with one record per
`(repository, architecture)` pair. For an architecture with several python-version legs
(x86-64 has three), the merged `tests_green` is the **conservative** value: the
architecture is green only when *every* leg of that architecture is green. The per-leg
original values are preserved in each record's `per_leg` array. TensorLBM and TensorFEM
have no CI legs in this run — they are recorded as absent (no fabricated records).

Hardware is named by instruction-set family only (`x86-64`, `arm64`); no site, vendor,
node or device model identifiers belong in the evidence file.

## Result (run 52408478767, head 32dd33c0)

| leg | arch | tests_green | kernel_path_probe | kernel_path_expected | probe |
|---|---|---|---|---|---|
| `ci-evidence-x86-64-py3.10` | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-x86-64-py3.11` | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-x86-64-py3.12` | x86-64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |
| `ci-evidence-arm64-py3.11` | arm64 | false | `scipy_eigh` / `scipy_invgauss` | `scipy_eigh` / `scipy_invgauss` | pass |

Merged metrics (from `result.json`, schema-validated): `architectures_green=0`,
`kernel_path_asserted=1`, `repositories_green=0`, `case_index_complete=1`;
acceptance `failed` (2/4).

### Pre-existing failures on TensorPhysics main (diagnosis, read-only)

The `tests` job is red on every leg because of pre-existing unrelated failures on
TensorPhysics `main` (not introduced by the CI-matrix work). Per-leg counts:
x86-64 py3.10 27 failed / 8586 passed, x86-64 py3.11 28 failed / 8592 passed,
x86-64 py3.12 30 failed / 8590 passed, arm64 py3.11 29 failed / 8591 passed. The failing
files include `tests/test_underwater_acoustic_tl.py`,
`tests/test_temporal_order_gate_debug.py`, `tests/test_stiffened_panel.py`,
`tests/test_bem_freq_verification.py`, `tests/test_conservative_field_mapping_3d.py`,
`tests/test_criterion_prereg_doc_report.py`, `tests/test_acceptance_records_audit.py`,
`tests/test_envelope_v2.py`, `tests/test_marginal_ice_wave_ship.py`,
`tests/test_p387w2_n07_ice_foundation_tiers.py`, `tests/test_cross_solver_conservation.py`
(one-line reasons in `docs/research/REPORT_W1-AG-10E.md` §3).

**Probe itself**: `tests/test_kernel_path.py` (12 passed) and
`tests/test_ci_evidence.py` (7 passed) pass on **every** leg, and the `ci_evidence.py`
output on each leg reports the accelerated paths (`scipy_eigh`, `scipy_invgauss`) — the
kernel-path assertion is satisfied on both ISAs; the case fails only on the
`tests_green`/repository-coverage criteria.

## Running

```bash
# 1. regenerate the case index (deterministic)
python3 benchmarks/cases/build_index.py
python3 benchmarks/cases/build_index.py --check

# 2. validate evidence and emit metrics + result (once evidence exists)
python3 -m tensorbench.cli run --spec benchmarks/cases/tp_ci_arch_matrix/spec.json --output <dir>
# or directly:
python3 benchmarks/cases/tp_ci_arch_matrix/workload.py \
  --spec benchmarks/cases/tp_ci_arch_matrix/spec.json \
  --evidence benchmarks/cases/tp_ci_arch_matrix/evidence/ci_evidence.json \
  --metrics metrics.json --result result.json

# 3. unit tests
python3 -m pytest tests/test_tp_ci_arch_matrix_case.py -q
```

## Status semantics

`benchmark.status` in `spec.json` uses the `docs/BENCHMARK_SPEC.md` §1 vocabulary
(`proposed` here). The top-level `status` field is the case lifecycle status read by
`build_index.py`; it is `experimental` because real evidence has been registered and the
workload has run once, but the acceptance criteria are not all met (the agenda is
falsified for the repository-coverage and green-architecture criteria on this run).

## TensorBench-side verification (full pytest)

`python3 -m pytest -q -p no:cacheprovider --continue-on-collection-errors tests/` on this
branch: **3 failed / 355 passed / 5 skipped** (30.6s); clean `main` baseline
(origin/main 575483a): **0 failed / 358 passed / 5 skipped** (27.2s). The 3 new failures
are all in `tests/test_tp_ci_arch_matrix_case.py` and assert the pre-registration
`pending` state (`spec["status"] == "pending"`, no `result.json`, index status
`pending`); they are the expected consequence of registering this case as
`experimental` and are **not** modified here (scope constraint: `tests/` and existing
assertions are untouched).
