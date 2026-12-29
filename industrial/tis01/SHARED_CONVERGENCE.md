# TIS-04 first executable convergence check
AG-01 already exists: TensorPhysics owns the common GEMM/VJP module, and
TensorBench owns the shared spec and result at benchmarks/cases/tp_gemm_d3q19_step_ad.
No implementation duplicated. Run from repository root:
`python -m tensorbench.industrial_shared benchmarks/cases/tp_gemm_d3q19_step_ad industrial/tis01/shared_revision_snapshot.json`.

This recomputes the nine medians from 81 archived samples using existing
TensorBench criteria.py and spec thresholds. The checked source blobs in the
audit are criteria.py a347715a9c5b40e4904002c5296a1a3fc231940e, spec.json
f0cf25b5ec447ef199cbc88c3b176245beaecfbb, pinned.json
99f88126ea32781307652e2204217ac35582f4bf, result.json
a287aef3fad2b9d9464148c35a135208037c8dbe (TensorBench main
58086d81bdc74f93e4dcd903ffa3d10c0494dc48). All nine archived checks pass.
All four pinned implementation/consumer revisions differ from the audit main
snapshots; exit 1 prevents treating archive parity as evidence on current main.
This is not a new timing run and does not show actual regressions. New
measurement on exact current revisions or documented unaffected-code review
is needed. No automatic migration: owners must approve and test each adapter.
For future use, provide a fresh trusted revision snapshot; the committed one
is a historical record. Remaining INFRA-01~08 mapping and component adoption
require owner-side audit; do not replace this with new unverified infrastructure.
