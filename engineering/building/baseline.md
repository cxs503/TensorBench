# Whole-building structural design maturity baseline

**As of:** 2026-12-30
**Scope:** TensorFEM, TensorCAD and the public TensorArchitect repository
**Method:** read-only source, documentation, test-surface and repository-metadata audit at immutable commits. No solver repository was changed and no remote test suite was executed for this card.

> **Safety:** This baseline is not a professional review, code-compliance certificate or construction approval. Safety-related outputs still require legally required licensed review, signatures and seals.

## 1. Rating rule

The canonical L0–L5 definitions and evidence requirements are in [`../MATURITY.md`](../MATURITY.md); this card does not redefine them. A capability without an independent verification record is capped at L2. A missing executable capability is a gap with `level: null`; it is not mislabeled L0. Scenario evidence must preserve the observed repository commit, source path or immutable URL, SHA-256, and the audit limitation that remote tests were not executed. No repository-wide completion fraction is reported.

## 2. Repository facts

| Repository | Observed commit | Relevant fact | Evidence grade |
|---|---|---|---|
| TensorFEM | `1a9914ae9add1de23408d8077d61b61abcefbd14` | 2577 Python files; frame, modal, continuum, shell, contact and generic workflow primitives | REAL |
| TensorCAD | `ffbe1677fc704768317314d7ce5b9470818bae68` | 1652 Python files; generic geometry, mesh, exchange and solver-handoff primitives | REAL |
| TensorArchitect | `5cbacf32923ee90c95f0000d337110a1ff00132f` | Public repository exists; default branch `main`; latest observed commit `2026-12-30T01:05:16Z`; building and structural source modules are present | REAL |

TensorArchitect was inspected through public repository metadata and source files. It was not cloned locally and its tests were not run in this audit.

## 3. Evidence-backed capabilities

### 3.1 TensorFEM

- **2D frame static analysis — L1, claimed.** `frame2d.py` implements a three-DOF-per-node Euler–Bernoulli frame solver. `frame_benchmarks.py` and `docs/frame-benchmarks.md` register cantilever tip and uniform-load references with a relative-error limit of 0.03. This is algorithm evidence, not whole-building evidence.
- **Modal and effective-mass primitives — L1, claimed.** `modal_participation.py` computes participation factors, effective mass and cumulative fractions. The accompanying report compares beam modal roots and mass identities with closed forms and explicitly retains coarse-mesh and free–free failures. Those failures are not converted to passes here.
- **Generic multistep workflow — L1, claimed.** `analysis_workflow.py` provides versioned plans, registered structural/thermal/modal steps, deterministic jobs, checkpoints and ResultDB output. The documented stable subset does not establish a gravity–wind–seismic building workflow.

### 3.2 TensorCAD

- **Generic geometry, mesh and solver handoff — L1, claimed.** The README, `export.py` and `exchange.py` document parametric geometry, mesh gates, STL/STEP facet exchange and FEM handoff. The evidence is generic computational-geometry evidence, not building-model evidence.
- **Sketch constraints — L1, claimed.** `sketch.py` solves two-dimensional constraint systems. It is not a construction-drawing writer.

### 3.3 TensorArchitect

- **BIM and building model — L1, claimed.** The public README describes editable building, level, wall, opening, slab, stair, IFC/OBJ/DXF/SVG and delivery capabilities. The repository explicitly keeps `engineeringApproved: false`.
- **Whole-building static and modal source modules — L1, claimed.** Source files `dist/core/structural/whole-building-static.js` and `dist/core/structural/bim-building-modal.js` exist, together with a whole-building capacity test. They were not executed here and are not an independent scenario verdict.
- **RC member-check and reinforcement-schedule source modules — L1, claimed.** Frame member-check and slab bar-schedule modules exist. The visible independent reinforcement script states a narrow synthetic straight-bar scope and does not establish complete member-design acceptance.
- **Building drawing source module — L1, claimed.** `dist/core/building-drawings.js` and `docs/BUILDING_DRAWINGS.md` describe DXF/SVG drawing sets, indexes, hashes and an independent reader. The documented delivery state remains a coordination draft.

## 4. Self-claims separated from evidence

The following are repository self-descriptions, not independent acceptance:

- TensorFEM describes itself as verification-first and lists many stable or qualified primitives. This card credits only the specific frame, modal and workflow evidence identified above.
- TensorCAD describes gated geometry and export. This card does not extend that claim to building floors or construction drawings.
- TensorArchitect describes extensive building and structural workflows. This card records source presence at L1 claimed and does not infer L2–L5 without an independent scenario verdict.

## 5. Gaps

1. No qualified Round 1 whole-building reference case was registered before this card.
2. No TensorFEM whole-building gravity–wind–seismic workflow was found.
3. No verified building code-check clause registry was found.
4. No independent building-scenario verification record was found.
5. No building-level mass-participation and storey-drift acceptance workflow was found.
6. No TensorCAD building geometry or construction-drawing production module was found.
7. No integrated TensorFEM–TensorCAD–TensorArchitect geometry-to-drawing chain was found.
8. No real-building L3 dataset, qualified independent reference or professional review record was available.

## 6. Baseline conclusion

The ecosystem has credible primitive kernels and relevant remote building-model source code. It has not yet demonstrated the scenario-level capability required for whole-building structural design. The correct next step is the pre-registered Round 1 L1→L2 bridge on a synthetic portal frame, followed by independent verification. L3 real-building work must remain deferred until the Round 3 qualification package exists.
