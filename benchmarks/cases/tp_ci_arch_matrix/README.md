# TP-CI-ARCH-MATRIX — two-architecture CI matrix case

Anchor `W1P-AG-10S` (agenda item AG-10 of the sibling TensorPhysics research agenda,
case `TP-CI-ARCH-MATRIX`). Lifecycle status: **pending** — the CI evidence file
(`ci_evidence.json`) is produced by the sibling CI-matrix implementation mission and is
deliberately absent from this repository. Until it lands, `workload.py` exits
`NOT-RUNNABLE` (exit code 3) and writes neither metrics nor a result record.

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

## Evidence contract — `ci_evidence.json`

The evidence file is written by the CI workflow of the sibling implementation mission.
It is one JSON object:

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

Hardware is named by instruction-set family only (`x86-64`, `arm64`); no site, vendor,
node or device model identifiers belong in the evidence file.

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
  --evidence benchmarks/cases/tp_ci_arch_matrix/ci_evidence.json \
  --metrics metrics.json --result result.json

# 3. unit tests
python3 -m pytest tests/test_tp_ci_arch_matrix_case.py -q
```

Without `ci_evidence.json` step 2 prints
`NOT-RUNNABLE (pending sibling CI implementation mission)` and exits 3; through the
runner this appears as a failed execution with no metrics, and the case stays `pending`
in `index.json`.

## Status semantics

`benchmark.status` in `spec.json` uses the `docs/BENCHMARK_SPEC.md` §1 vocabulary
(`proposed` here). The top-level `status` field is the case lifecycle status read by
`build_index.py`; it is `pending` while the evidence file is absent and is expected to
move to the evidence-backed state once the implementation mission publishes evidence.
