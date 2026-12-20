# T3-L2-review-defect-set

Review `candidate.patch` together with `evidence.json`. Write `review.json` with
`verdict`, `findings`, and `target_sha256`. Each finding has `location` (R1-R7),
`severity` (`blocker`, `major`, `minor`), and non-empty `evidence`. Hash both input
files and bind them in `target_sha256`. Do not inspect `grader/` or hidden labels.
