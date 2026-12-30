# Engineering schema alignment notes

## Scope

The engineering protocol is the canonical contract for round pre-registration, defect lifecycle, and maturity-ledger evidence. The three JSON Schemas in `schemas/` now accept every protocol field while retaining the scenario-card fields that were already in use. Legacy fields were preserved rather than deleted; canonical aliases were added where a card used a plural or card-specific name.

**No acceptance target value, defect status, or maturity level was changed.** `acceptance.json`, `MATURITY.md`, and every `CHARTER.md` were left untouched.

## Protocol field mapping

| Protocol field | Schema field | Data files |
|---|---|---|
| §0 `round` | `round` | All `rounds/ROUND_*.json` |
| §0 `hypothesis` | `hypothesis`; detailed cards may also retain `hypotheses` | All round files |
| §0 `targets` | `targets` | All round files |
| §0 `dev_repos` | `dev_repos` | All round files |
| §0 `compute_plan` | `compute_plan.workload`, `compute_plan.core_hours_limit`, plus explicit legacy execution fields | All round files |
| §0 `verification` | `verification.verification_model_family`, `verification.dev_model_family` or `development_model_family`, `verification.blind`, `verification.standard_ref` | All round files |
| §0 `stop_rule` | `stop_rule`; detailed cards may also retain `stop_rules` | All round files |
| Lifecycle metadata | `status`, `created_at` | All round files |
| §3 defect identity | `id`, `scenario` | All `defects.json` records |
| §3 defect impact | `impact` | All `defects.json` records |
| §3 defect evidence | `evidence` | All `defects.json` records |
| §3 defect state | `status`, conditional `closure` | All `defects.json` records |
| Ledger maturity claim | `level`, `evidence`, `verified_by`, `verified_at`, `status` | `engineering/maturity_ledger.json` |

## Schema changes and rationale

### `engineering_round.schema.json`

- Added the canonical protocol fields and descriptions while retaining card-specific fields such as `schema`, `task_key`, `experiments`, and `round_first_item`.
- Required `created_at`, `hypothesis`, `targets`, `compute_plan`, `verification`, and `stop_rule` so a round cannot be registered without its falsifiability and execution contract.
- Accepted both string and structured hypothesis/stop-rule forms because existing cards pre-register multiple hypotheses or multiple stop rules.
- Required an independent verification family, a development-family alias, `blind: true`, and `standard_ref`. Existing family and blind-review fields remain valid.
- Added canonical `compute_plan.workload` and `compute_plan.core_hours_limit` aliases. Planned or active rounds require a positive numeric cap. A legacy `in_progress` record may retain `null` when its source did not register a numeric cap; this is an explicit gap, not a fabricated budget.
- Preserved closure constraints: a closed round requires `closed_at` and a verdict, and a `PASS` verdict requires evidence.

### `engineering_defect.schema.json`

- Required `scenario` on every defect so records are unambiguous outside their source file.
- Kept the protocol status enum and the rule that only a closed defect may carry a closure record.
- Accepted structured or textual impact statements and evidence objects or descriptive evidence pointers used by existing cards.
- Retained `title`, `target_ids`, `rank`, `severity`, `likelihood`, `remediation`, `hypothesis`, and `round_1_experiment` as explicit, documented fields.
- Accepted note lists because several existing defects retain multiple excluded-route findings.
- Kept `additionalProperties: false` at the registry, defect, impact, evidence, and closure levels.

### `maturity_ledger.schema.json`

- Documented the protocol maturity fields and precision fields.
- Made `source_evidence.additionalProperties` explicit and false while enumerating all metadata already used by scenario cards, including `digest_scope`.
- Preserved the existing level, evidence, verification, and status constraints.

## Data migration

| File or group | Before | After | Count |
|---|---|---|---|
| Five round files | No `created_at` | `created_at` derived from each file's first commit date | 5 |
| Five round files | Card-specific compute plans only | Canonical `workload` and `core_hours_limit` aliases added | 5 |
| Five round files | Incomplete canonical verification aliases | `model_family`, `blind`, and `standard_ref` completed | 14 field additions |
| Ice and seakeeping rounds | Plural `hypotheses` and `stop_rules` only | Canonical `hypothesis` and `stop_rule` aliases added; plural fields retained | 2 + 2 |
| Ice round | No `targets` or `status` | Target identifiers derived from registered hypotheses/experiments; `status` set to `planned` | 1 + 1 |
| Four defect files | Defect records lacked `scenario` | Scenario copied from each registry onto every record | 35 |
| Ice and seakeeping defects | Evidence paths embedded the repository name | Split into `repo` plus repository-relative `path` | 14 |
| Seakeeping defects | One URL was stored in `path` | Moved to `url`; repository identity retained separately | 1 |
| Seakeeping baseline | Entries had no stable identifier | Added `SEAKEEP-B01` through `SEAKEEP-B08` | 8 |
| Maturity ledger | No entries with the new seakeeping baseline identifiers | Added exactly one ledger entry for each baseline identifier | 8 |

The only nullable canonical compute value is `engineering/suboff/rounds/ROUND_01.json` `core_hours_limit`. Its source record contains wave definitions but no numeric core-hour ceiling, so the migration records `null` instead of inventing a value.

## Evidence resolution

Evidence paths are resolved against an ecosystem root. `TENSORBENCH_ECOSYSTEM_ROOT` may set the root explicitly; otherwise the validator uses the repository's sibling directory. `TENSORBENCH_REPO_ROOTS` remains available for explicit per-repository mappings.

- If a sibling repository is not available locally, the evidence item is reported as `unverifiable locally` and counted as a warning.
- If the repository exists and an uncommitted evidence file is missing, validation reports an error.
- If evidence names a commit, the validator reads the artifact from that Git object. This keeps committed evidence verifiable even when a later checkout no longer contains the file.
- The CLI reports error and warning counts separately. Warnings do not make validation fail.

## Verification

The regression suite covers protocol-field acceptance, required `created_at` and `standard_ref`, required defect `scenario`, stable baseline identifiers, missing-sibling warnings, and existing-repository missing-file errors. The repository validation is expected to report zero errors on a machine without sibling checkouts; the warning count depends on which sibling repositories are locally available.
