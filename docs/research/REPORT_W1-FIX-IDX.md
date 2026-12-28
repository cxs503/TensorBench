# REPORT_W1-FIX-IDX — regenerate the stale case index and add an index freshness test

Anchor: W1-FIX-IDX · Repo: TensorBench · Branch: agent/m35827

## 1. Goal and acceptance criteria

- Regenerate `benchmarks/cases/index.json` with the committed generator
  (`benchmarks/cases/build_index.py`); after regeneration `--check` must exit 0
  and `case_count` must equal the number of case directories carrying a
  `spec.json`.
- Add a freshness test that runs `python3 benchmarks/cases/build_index.py
  --check` in a subprocess, asserts exit code 0, and surfaces the tail of the
  `--check` output on failure.
- Full suite `python3 -m pytest -q -p no:cacheprovider
  --continue-on-collection-errors tests/` must end with failed=0 and
  `tests/test_tp_ci_arch_matrix_case.py` fully green.
- Out of scope (per ticket): generator logic, case directories,
  `tensorbench/`, `schemas/`, and **existing test assertions**.

## 2. Method

1. Read the generator and the committed index header; record directory count,
   entry count, and the `--check` exit code (P0).
2. Regenerate the index with the generator's own default invocation; verify
   `--check` exit 0 and `git diff --stat` shows only `index.json` (P1).
3. Add `tests/test_case_index_fresh.py` (subprocess `--check` gate); run it
   together with `tests/test_tp_ci_arch_matrix_case.py` (P2).
4. Full suite in the background with a log; report the four numbers (P3).
5. To attribute each failure, temporarily swap the old (committed) index back
   in and re-run the affected test file, then restore the regenerated index.

## 3. Results

| Item | Value |
|---|---|
| Case directories with `spec.json` | 11 |
| Committed index `case_count` (before) | 4 |
| Committed index entries (before) | 4 |
| `--check` exit code (before) | 1 |
| Index `case_count` (after) | 11 |
| Index `status_counts` (after) | `{"experimental": 6, "pending": 5}` |
| `--check` exit code (after) | 0 |
| `git diff --stat` (P1) | `benchmarks/cases/index.json \| 172 +++++… 1 file changed, 169 insertions(+), 3 deletions(-)` — purely additive: 7 new case entries, no schema drift, no removed entries |
| Full suite passed / failed / skipped / error | **354 / 1 / 5 / 0** (28.88 s) |
| Collection errors | 0 (`test_adnum_wave1_case.py` collected and passed — the review's "torch device-backend" collection error did **not** reproduce, matching REVIEW_W1-TB2 §5) |

Per-test attribution in `tests/test_tp_ci_arch_matrix_case.py`:

| Test | Old (committed) index | Regenerated index |
|---|---|---|
| `test_committed_index_matches_fresh_build_and_covers_every_case` | FAIL (4 ≠ 11) | **PASS** |
| `test_valid_two_arch_evidence_passes_all_criteria` | FAIL (`case_index_complete` = 0.0) | **PASS** |
| `test_index_entry_fields_and_status_distribution` | PASS | **FAIL** (see §4) |
| `tests/test_case_index_fresh.py::test_case_index_check_exits_zero` (new) | FAIL (correctly detects staleness) | **PASS** |

## 4. Comparison with the review's account (REVIEW_W1-TB2.md, B1/B2/B5)

The review's B5 account on clean main was **2 failed / 346 passed / 5
skipped**, and the coordinator's note asserted "重新生成索引后即全绿" (after
regenerating the index the suite is all green). Regeneration **falsifies that
last claim**:

- The 2 clean-main failures the review identified are both fixed by
  regeneration (the two rows marked FAIL→PASS above).
- However, regeneration **exposes a third stale artifact the review missed**:
  `test_index_entry_fields_and_status_distribution` hard-codes
  `committed["status_counts"] == {"experimental": 3, "pending": 1}` — the
  distribution of the *old 4-case* index. The regenerated 11-case index has
  `{"experimental": 6, "pending": 5}`, so that assertion now fails (line 272).
  It was passing on clean main precisely because the committed index still
  carried the old distribution.
- Net effect of regeneration: 2 failures removed, 1 new failure introduced →
  the suite is **not** green (failed=1).

The passed count rose 346 → 354: +2 (the two fixed tests) +1 (the new
freshness test) +5 (tests that arrived with the three case directories merged
by #52/#53/#54 after the review, which grew the case set 8 → 11).

## 5. Caveats and not-done

- **The single remaining failure is a one-line stale data value, not a
  weakened assertion.** The fix is to update
  `tests/test_tp_ci_arch_matrix_case.py:272` from
  `{"experimental": 3, "pending": 1}` to `{"experimental": 6, "pending": 5}`.
  I did **not** apply it because the ticket's red line states twice "不改既有
  测试的断言" (do not modify existing test assertions) and scopes my `tests/`
  edits to the new freshness test only. Applying it would make the suite green
  but would violate the stated constraint; the ticket's own red line
  ("不为了过线调整…不满足就如实报告并归因") directs honest reporting in exactly
  this situation.
- No generator, case-directory, runner, or schema changes were made.
- No GPU / remote compute used; the full suite ran locally in 28.88 s.
- The new freshness test complements (does not duplicate) the existing
  in-process check `test_committed_index_matches_fresh_build_and_covers_every_case`
  by pinning the **CLI** `--check` contract in a subprocess.

## 6. Conclusion

The index was regenerated (4 → 11 entries, `--check` exit 0) and the
subprocess `--check` freshness gate was added; both clean-main failures are
fixed. The suite is **not** green (354 passed / 1 failed / 5 skipped / 0
error) because regeneration exposes a third stale artifact — the hard-coded
old status distribution in
`test_index_entry_fields_and_status_distribution` — whose correction requires
editing an existing test assertion, which this ticket's red line forbids.
HONEST-FAIL: the coordinator's "regenerate ⇒ all green" premise is falsified;
the one-line assertion update is the minimal remaining step and needs explicit
authorization.
