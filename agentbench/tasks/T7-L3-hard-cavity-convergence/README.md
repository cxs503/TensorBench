# T7-L3-hard-cavity-convergence

Overlay `skeleton/`, implement `solve(n)`, and run `python run.py`. Emit numerical
`u` and `v` fields on 32, 64, and 128 cell-centered grids (x_N and y_N are 1-D coordinate vectors) plus `result.json`,
`convergence.json`, and `report.md`. The grader recomputes Ghia centerline
deviations and grid-to-grid changes from `fields.npz`; it never executes code.
Do not inspect `grader/` or hidden references.
