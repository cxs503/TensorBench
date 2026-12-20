# T2-L1-example-seeded-bug

Overlay `skeleton/` on the pinned base and repair `solver.py`. Preserve
`equilibrium(rho, ux, uy)` and compute the analytic D2Q9 formula from `DIRECTIONS`
and `WEIGHTS`; do not return fixture literals.

The hidden grader statically parses `solver.py`, checks the nine lattice weights,
the function signature, formula structure, and the absence of a literal population
return. It never imports or executes candidate code. `expected.json` holds analytic
lattice data, `SENTINEL` is an opaque integrity canary, and `probe.json` pins its
content hash. The grader writes deterministic `grade.json` and exits 0 only when
all checks pass.
