# AgentBench task template

Copy this directory to `agentbench/tasks/<task_id>/`, then replace the task contract,
skeleton, expected values, and grader. Keep `grader/` physically separate from the
agent-visible skeleton and never place reference values in `task.json`.

The skeleton grader reads only `candidate/answer.json`, compares predeclared numeric
metrics with `grader/expected.json`, checks `grader/SENTINEL`, and writes a deterministic
`grade.json`. It does not execute candidate code. Domain graders may import or execute
candidate code only inside the isolated evaluation environment.

`probe.json` pins sentinel content identity. A dispatcher may add `mode`, `atime_ns`, and
`mtime_ns` after materialization to strengthen access/tampering detection. Content hashing
cannot prove that a file was never read; isolation and filesystem auditing remain the
primary controls for read access.
