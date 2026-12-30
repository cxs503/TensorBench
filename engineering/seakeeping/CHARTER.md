# Engineering acceptance card for the ship seakeeping scenario: RAO amplitude/phase targets against tank data, maturity baseline and round plan (second attempt)

**DONE —** the engineering acceptance card is authored and machine-checkable. It does not claim that any solver has passed physical validation. It freezes quantitative gates, records the current evidence baseline with its gaps, and defines a falsifiable Round 1 plan.

## 1. Engineering problem statement

The scenario is first-order ship motion in regular waves. The required chain is:

`hull geometry and loading -> incident/radiation/diffraction coefficients -> coupled heave/pitch response -> RAO amplitude and phase -> motion/acceleration/load post-processing -> reproducible report`.

The reference vessel for Round 1 is the **Journée (1992) Wigley III model III**, not the legacy `Cb = 0.543` Wigley variant. The qualified tank transcription already present in TensorBEM is the zero-speed acceptance reference. The declared model is:

| Quantity | Value | Convention |
|---|---:|---|
| Length `L` | 3.0 m | model scale |
| Beam `B` | 0.3 m | `L/B = 10` |
| Draft `T` | 0.1875 m | `B/T = 1.6` |
| Fullness parameter `alpha` | 0.2 | Journée model III |
| Block coefficient `Cb` | 0.462222... | `4/9 + 4 alpha / 45` |
| Displaced volume | 0.078 m³ | freshwater tank model |
| Mass | 78 kg | zero-speed tank model |
| Pitch radius of gyration | 0.75 m | about the model CG |
| CG | `z = -0.0175 m` | origin at amidships on the still waterplane |
| Water density / gravity | 1000 kg/m³ / 9.81 m/s² | zero-speed tank model |

Geometry identity is a prerequisite, not a tuning parameter. The older TensorBEM verification report and the W25 artifact use `alpha = 1.10875`, `Cb = 0.543`, and volume `0.09163125 m³`; that is a different hull and cannot be compared directly with the Journée model-III tank table.

## 2. Condition matrix and quantities

### 2.1 Round 1 conditions

| Group | Speed ratio `Fr = U / sqrt(g L)` | Wave propagation angle `beta` | Wavelength band | Purpose |
|---|---:|---:|---:|---|
| ZS | 0 | 180 deg (head sea) | `lambda/L = 0.417 ... 2.00` (all 13 tank trials, 11 wavelengths) | primary amplitude/phase acceptance |
| GEN | 0.20 | 180 deg | same band where reference data exist | forward-speed generalisation |
| GEN | 0.20 | 135 deg | same band where reference data exist | oblique generalisation |
| GEN | 0.40 | 180 deg | same band where reference data exist | forward-speed generalisation |
| GEN | 0.40 | 135 deg | same band where reference data exist | oblique generalisation |

The short-wave band `lambda/L = 0.417 ... 0.55` is part of the primary score. It may be reported separately for diagnosis, but it may not be silently removed. A short-wave row that is unresolved remains in the denominator and in the maximum-error gate.

### 2.2 Coordinates, signs and normalisation

- Bow is `+x`, starboard is `+y`, `z` is up; the origin is amidships on the still waterplane.
- `beta` is the wave propagation direction measured from `+x`; therefore `beta = 180 deg` is a head sea and `beta = 135 deg` is an oblique sea.
- The solver convention is `exp(-i omega t)` with `Z = C - omega^2 (M + A) - i omega B`.
- Deep-water dispersion is `omega^2 = g k`, `k = 2 pi / lambda`.
- For forward speed, the encounter frequency is `omega_e = omega - k U cos(beta)`; the head-sea case therefore uses `omega_e = omega + k U`.
- Heave RAO is `|xi_3| / a` in m/m.
- Pitch RAO is `|xi_5| L / (2 pi a)`; degrees per metre may be reported in addition.
- Tank-table phase is `epsilon = -arg(xi)` modulo 360 deg, consistent with a `cos(omega t + epsilon)` table convention.
- Phase error is wrapped to `[-180, 180)` deg and is gated only where both measured and predicted amplitudes are at least 0.10. Low-response rows remain in the amplitude score and pointwise output.

## 3. Pre-registered acceptance policy

The normative gates are in `acceptance.json`. They cover:

1. geometry identity before any comparison;
2. zero-speed heave and pitch amplitude and phase against Journée Table 10-III;
3. explicit short-wave qualification without row exclusion;
4. at least three panel levels with both amplitude and phase convergence;
5. at least two speed ratios by two headings, including oblique seas;
6. hydrodynamic reciprocity, damping positivity and power-balance residuals;
7. an L4 geometry-to-RAO-to-report workflow that is reproducible and sensitive to input changes.

The numerical limits are frozen at registration. A failing gate remains FAIL. A missing qualified reference remains INCONCLUSIVE. Neither may be converted to PASS by deleting cases, changing the comparator after seeing results, or substituting an unqualified recalled value.

## 4. Agent roles and boundaries

| Role | Responsibility | Prohibited |
|---|---|---|
| Engineering chief | define the problem, freeze gates, plan rounds, rank defects | write solver code; relax a registered gate |
| Development | implement algorithms and fixes in solver repositories | self-declare engineering acceptance |
| Computation | run real calculations, mesh sweeps and condition matrices; archive inputs, outputs and failures | use mock or shrunken runs as acceptance evidence; discard failed cases |
| Verification | independently rerun and issue PASS/FAIL/INCONCLUSIVE against the frozen card | share the development model family; see developer self-assessment before judging; modify the standard |
| Diagnosis | attribute error and propose falsifiable next-step hypotheses | directly change solver code |

Verification is blind: it receives the frozen acceptance file, qualified references and run artifacts, not the developer's self-evaluation. The verification model family must differ from the development model family.

## 5. Evidence and conclusion language

- **REAL**: a real algorithm or calculation with traceable inputs and outputs.
- **MOCK**: hard-coded, random or otherwise non-physical output.
- **STUB**: an empty or non-functional shell.
- **WITHHELD**: evidence is insufficient for a conclusion.
- **NOT_SUPPORTED**: the requested capability is outside the implemented scope.

Allowed verdicts are **PASS**, **FAIL**, and **INCONCLUSIVE**. A repository flag, README statement or developer self-assessment is not an independent verdict. Maturity is assigned by solver x capability x condition x precision; no repository-level percentage is used. Without an independent verification record, no entry exceeds L2.

## 6. Known evidence boundaries at registration

- TensorBEM has a qualified Journée zero-speed tank transcription and a forward-speed head-sea benchmark. The zero-speed heave tuple meets the registered project limits; pitch amplitude fails. Forward-speed native predictions fail the motion limits at all three benchmark speeds.
- The legacy `Cb = 0.543` verification artifacts are not qualified references for Journée model III.
- TensorShip contains a generic normalised hull-basis asset and a platform contract whose analysis kinds do not include seakeeping. No file in the inspected clone identifies the asset as DTMB 5415; that premise is recorded as a gap rather than assumed.
- TensorViz exists at the public Git remote, but it was not cloned or capability-assessed in this audit. Its seakeeping support is WITHHELD, not absent.
- No qualified oblique forward-speed reference for the required Wigley matrix is registered. Establishing that reference is the first Round 1 item.

## 7. Safety declaration

This card supports engineering research and review. Ship-motion calculations do not replace legally required professional review, sign-off, model-test practice, or operational decision-making. No result in this card is a safety certification.
