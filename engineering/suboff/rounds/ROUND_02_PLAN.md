# Round 2 plan — distinguish statistical-window error from grid-discretization error

**DONE —** Round 2 is pre-registered as planned. No Round 2 result is asserted.

## 1. Decision and competing alternatives

The decision is which attribution should drive the next LBM main-anchor engineering round:

- **Alternative A — statistical-window error:** the dominant error is insufficient flow-through time and averaging window.
- **Alternative B — grid-discretization error:** the dominant error is spatial resolution and geometry/voxelization.
- **Alternative C — neither alone:** if both predeclared hypotheses fail, the next diagnosis must compare at least two physical/numerical attribution hypotheses rather than repeating the same runs.

The two highest-impact open defects are `SUBOFF-D01` (no qualified stationary main-anchor result) and `SUBOFF-D02` (no valid grid-convergence evidence). `SUBOFF-D03` is the statistical sub-defect used by Alternative A.

## 2. Falsifiable hypotheses

### SUBOFF-R2-H1 — fixed-grid window effect

**Statement.** At fixed \(L=180\), extending the stationary sample from 10 to 20 flow-throughs will reduce CI95 to at most 1% and the main-anchor \(C_T\) deviation to at most 5%.

**Falsified if.** After the 20-flow-through arm, CI95 remains above 1% or the absolute relative deviation from 0.003142 remains above 5%.

**Target mapping.** `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-STAT-STATIONARITY`, `SUBOFF-CONV-STEP`.

### SUBOFF-R2-H2 — grid-resolution effect

**Statement.** A three-level \(L=120/180/240\) ladder at a protocol-compliant 10-flow-through window will satisfy the pre-registered grid-convergence bundle and bring the finest-grid main-anchor \(C_T\) deviation to at most 5%.

**Falsified if.** No GCI or monotonic path is obtained, the pressure or viscous component fails its threshold, or the finest-grid deviation remains above 5%.

**Target mapping.** `SUBOFF-CONV-GRID`, `SUBOFF-RES-LBM-ANCHOR`, `SUBOFF-STAT-STATIONARITY`.

## 3. Controlled experimental design

### Factors and controls

| Factor | Levels | Held fixed |
|---|---|---|
| Sampling window | 10 and 20 flow-throughs at \(L=180\) | Geometry, Reynolds number, inlet state, collision model, wall model, viscosity floor, force observer and code commit |
| Grid resolution | \(L=120,180,240\) at 10 flow-throughs | Reynolds number, inlet state, collision model, wall model, viscosity floor, force observer and code commit |
| Run order | Interleaved A/B order with a predeclared seed/order table | Scheduler admission policy and resource class |

The 10-flow-through arms are the minimum protocol-compliant windows: at least two warm-up flow-throughs plus eight sampled flow-through blocks. The 20-flow-through arm tests whether the remaining error is statistical. The three-grid ladder tests spatial convergence independently of the window extension.

### Baseline and comparator

- The baseline is the nearest archived main-anchor LBM configuration recorded in `SUBOFF-D01`, not a newly selected favourable run.
- The experimental comparator is the frozen wetted-area \(C_T=0.003142\) at \(Re_L=1.1647\times10^7\).
- Each arm is compared with the pre-registered thresholds in `acceptance.json`; thresholds are not tuned after inspection.

### Metrics and analysis

- Primary: absolute relative \(C_T\) error, CI95 from flow-through blocks, split-half difference and trend-slope-times-window.
- Convergence: total, pressure and viscous drag; observed order or GCI; finest adjacent change.
- Diagnostics: non-finite count, mass/residual metrics, force-closure audit, raw time-series location and effective significant digits.
- Analysis: report every arm, including failures; use the predeclared comparator; do not average across Reynolds numbers or normalization bases.
- Decision: support H1, support H2, support both, or support neither. A supported hypothesis is not an acceptance PASS until independently verified.

## 4. Repetitions and uncertainty

- Run each window arm twice with interleaved order when the budget permits; the second run is a repeatability check, not a replacement for the first.
- Run each grid level once at 10 flow-throughs; repeat the finest level only if the first run is stationary and the remaining budget permits.
- If a repeat is not run, mark repeatability `not_run`; do not infer it from a single trace.
- CI95 uses at least eight post-warm-up flow-through blocks. Arbitrary equal-length blocks are not acceptable.

## 5. Compute budget and safety limits

| Item | Pre-registered limit |
|---|---:|
| Total Round 2 budget | 160 core-hours |
| Per-job wall-clock cap | 24 hours |
| Checkpoint interval | At most 2 hours |
| Budget stop point | Stop launching new arms after 80% of the cap is consumed |
| Resource policy | Submit through the scheduler without naming a node |
| Admission failure | Record BLOCKED; do not substitute an unqualified run |
| Numerical failure | Stop the arm on non-finite state; preserve the failure artifact |
| Stationarity failure | Stop the arm at the predeclared window; do not extend it selectively to seek a pass |

The budget is a cap, not a target. If the predeclared experiment cannot be completed within the cap, the correct outcome is INCONCLUSIVE or BLOCKED.

## 6. Independent verification arrangement

The Development and Compute Agents use `DEV_FAMILY_PLACEHOLDER`. The Verification Agent uses `VERIFY_FAMILY_PLACEHOLDER`; actual model-family bindings remain outside the repository.

The verifier receives only:

- raw run artifacts and configuration identities;
- `acceptance.json`;
- `references.json`.

The verifier does not receive development self-evaluation as evidence. It may independently recompute metrics, reproduce selected calculations and write only `engineering/suboff/verdicts/` plus ledger updates to `baseline.json` and `defects.json`. It may not modify solver code, development tests, references or pre-registered targets.

## 7. Stop and escalation rules

1. **Immediate stop:** non-finite state, corrupted artifacts, admission closure or budget exhaustion.
2. **Arm stop:** stationarity failure at the predeclared window or a component-convergence failure that makes the arm non-diagnostic.
3. **No selective extension:** a failed 10-flow-through arm is not silently extended; the 20-flow-through arm must run as predeclared.
4. **Two-round no-improvement rule:** if Round 2 and the next round both show no improvement against `SUBOFF-D01`/`SUBOFF-D02`, the following diagnosis round must compare at least two attribution hypotheses. Candidate contrasts include wall-model/viscosity-floor coupling versus far-field/domain boundary error, and geometry/voxelization versus collision-operator/closure error.
5. **No threshold relaxation:** a failed hypothesis is recorded as FAIL or INCONCLUSIVE. The acceptance card is not edited to accommodate it.

## 8. Expected artifacts

- Predeclared run-order and configuration manifest.
- Raw force/pressure time series and final fields for every arm.
- Machine-readable metrics with source-artifact identities.
- Independent verdicts for H1 and H2.
- Updated baseline and defect ledger.
- A diagnosis note stating which alternative is supported, or why the result remains inconclusive.
