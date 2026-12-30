# Maturity baseline — ship seakeeping

> Baseline at registration (2026-12-30), by **solver x capability x condition x precision**. No entry is `verified`: no independent verification single exists for this scenario. Levels use the six-grade scale in `engineering/MATURITY.md`; `claimed` means the evidence is self-reported. Machine-readable form: `baseline.json`.

## Baseline table

| Solver | Capability | Condition | Precision evidence | Level | Status | Evidence (repository path, commit, sha256 prefix) |
|---|---|---|---|---|---|---|
| TensorBEM | zero-speed head-sea heave RAO | Journee Wigley III model III, beta=180 deg, lambda/L=0.417...2.00, 760 panels, 13 trials | amplitude RMS/max 0.04321/0.10929; phase RMS/max 7.14/18.17 deg; meets R1/R3 | **L2** | claimed | `benchmarks/journee_wigley3_zero_speed/scores.json`, `f2c5a2b5`, `5e254805` |
| TensorBEM | zero-speed head-sea pitch RAO | same condition | amplitude RMS/max 0.11067/0.35544; phase RMS/max 7.15/15.27 deg; amplitude fails R2 | **L1** | claimed | `benchmarks/journee_wigley3_zero_speed/scores.json`, `f2c5a2b5`, `5e254805` |
| TensorBEM | zero-speed short-wave pitch RAO | lambda/L=0.417...0.55, 760/1104/1512 panels | at lambda/L=0.50: measured 0.51; predicted 0.15456/0.15477/0.15493 | **L1** | claimed | `benchmarks/journee_wigley3_zero_speed/tensorbem_half_length.csv`, `f2c5a2b5`, `0de79090` |
| TensorBEM | forward-speed head-sea heave RAO | Fr=0.20/0.30/0.40, beta=180 deg | amplitude RMS 0.191/0.380/0.467; phase RMS 25.2/17.5/17.0 deg; fails | **L1** | claimed | `benchmarks/journee_wigley3_forward_speed/README.md`, `f2c5a2b5`, `7f791817` |
| TensorBEM | forward-speed head-sea pitch RAO | Fr=0.20/0.30/0.40, beta=180 deg | amplitude RMS 0.165/0.322/0.416; phase RMS 8.2/17.7/27.2 deg; fails | **L1** | claimed | `benchmarks/journee_wigley3_forward_speed/README.md`, `f2c5a2b5`, `7f791817` |
| TensorBEM | coefficient reciprocity and power balance | zero-speed, 760 panels, 11 wavelengths | symmetry A/B 8.76e-4/3.72e-4; power residual 1.75e-4; Q3 fails | **L1** | claimed | `benchmarks/journee_wigley3_zero_speed/tensorbem.csv`, `f2c5a2b5`, `343a85c7` |
| TensorBEM | RAO public-API input validation | malformed state/frequency/inertia/damping controls | 13/14 single-frequency and 4/5 sweep malformed cases rejected; 44 tests reported | **L1** | claimed | `docs/rao_input_validation/scan.json`, `f2c5a2b5`, `7459a390` |
| TensorShip + TensorBEM | 22 m catamaran zero-speed heave RAO code-to-code | headings 90/135/180 deg, identical reduced meshes | worst same-mesh gap 39.7072% at period 3.0 s and 960 panels; no experiment | **L1** | claimed | `benchmarks/cases/cat22_wake/ship-tensorbem-capytaine-comparison.json`, `7a3b8f41`, `77b55c1f` |

## Reading rules

1. **L2 claimed is the ceiling** without an independent verification record. The heave entry has a quantitative tank comparison but remains claimed.
2. **A failed tuple is not averaged with a passing tuple.** Zero-speed heave does not transfer its level to pitch, short waves, forward speed or oblique seas.
3. **The correct tank benchmark exists.** The Journee model-III zero-speed transcription is registered and supersedes recalled literals. The older `Cb=0.543` artifacts describe a different hull and are not acceptance references.
4. **Forward speed is implemented, not NOT_SUPPORTED.** The current repository contains `forward_speed.py` and a head-sea tank benchmark. The stale W25 limitation is retained only as historical artifact evidence.
5. **Physical constraints are not automatically satisfied.** The finest zero-speed mesh meets the reciprocity gate but fails the power-balance gate; this is tracked as a defect rather than explained away.
6. **No repository-level percentage is assigned.** Percentages in the table are precision evidence for a specific tuple, not maturity scores.

## Gaps

| Gap | Evidence state | Consequence |
|---|---|---|
| Oblique forward-speed Wigley reference | no qualified experiment or independently verified high-fidelity dataset registered | GEN1 oblique cells are INCONCLUSIVE; reference establishment is Round 1 item 1 |
| TensorShip DTMB 5415 provenance | inspected hull asset is generic and has no DTMB identifier; platform kinds omit seakeeping | cannot claim a DTMB-based product path from the inspected evidence |
| TensorViz seakeeping support | public repository exists at remote HEAD `84b71b6d`; content not assessed | WITHHELD, not absent; visualisation capability remains unknown |
| L4 end-to-end closure | no single versioned geometry-to-RAO-to-report workflow with clean and changed-input reruns | P1 remains open |

## Baseline to Round 1 mapping

| Baseline observation | Acceptance target | Round 1 action |
|---|---|---|
| Pitch amplitude fails, largest error at lambda/L=0.50 | R2, R5 | diagnose geometry/input convention, excitation and radiation hypotheses without dropping the row |
| Forward-speed native motion fails at all speeds | GEN1 | coefficient-substitution and mesh-sensitivity diagnostics; retain all failed cases |
| Power-balance residual exceeds gate | Q3 | audit matrix assembly, DOF scaling and phase/normalisation conventions |
| No oblique qualified reference | GEN1 | establish and register the reference before judging oblique cells |
| TensorShip platform scope and DTMB provenance gaps | G0, P1 | define a versioned geometry adapter and prove input-hash-sensitive reruns |
| TensorViz content unknown | P1 | clone and audit visualisation/report interfaces in a separate capability task |
| No independent verification single | all | blind verification from a different model family after Round 1 artifacts are frozen |
