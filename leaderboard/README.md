# AgentBench leaderboards

Canonical artifacts are generated from normalized run records:

```bash
python -m agentbench.leaderboard --input 'runs/agentbench/**/*.json' \
  --date YYYY-MM-DD --output-dir leaderboard
```

Outputs:

- `leaderboard/<date>.json` — schema-valid canonical object;
- `leaderboard/<date>.md` — rendered from that same object.

Failed, blocked, and over-budget attempts remain in denominators. A valid pass requires both
`grade.status=PASS` and `within_budget=true`. Rates include `n` and two-sided 95% Wilson
intervals. Missing denominators are `null`. Tasks with mismatched prompt or grader hashes are
excluded from comparative summaries and listed in `incomparable`.

The files dated 2026-12-20 are a synthetic smoke fixture, not a model ranking.
