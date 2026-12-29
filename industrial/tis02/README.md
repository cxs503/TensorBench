# TIS-03: verified local-evidence screening (second increment)

Use the existing industrial_gate screen and a stricter optional entry point:
python -m tensorbench.industrial_verified POLICY REVIEWS --root ARTIFACT_ROOT --ci-snapshot CI --target 3

For each passing review, the domain-approved policy criterion must now also
declare evidence: revision_pointer, match (nonempty JSON-pointer to expected
identity mapping), verdict_pointer and metric_pointers (one pointer for every
required numeric metric, no extras). The artifact is a local JSON file beneath
ARTIFACT_ROOT. The review supplies evidence_uri and evidence_sha256. The
wrapper resolves within the root, checks exact bytes, disallows duplicate JSON
keys, checks the actual revision, scope identity, positive verdict, and exact
numeric agreement before the existing threshold gate. A bad artifact is
withheld, never promoted. Missing or failed reviews remain missing/failed.

For L3+ the policy declares required_ci_workflows; CI snapshot must contain
project, revision and runs with name, head_sha, id, status and conclusion.
Exactly one run for each required workflow at the exact revision, completed
successfully, is required. Missing, duplicate, pending and stale runs are
not success. This is an offline check on a supplied snapshot, not a remote
GitHub API or cryptographic verification.

Policy and reviewer identities, protocol approval, CI source authenticity,
scientific validity of underlying data, and atomic read/immutable storage are
still external governance responsibilities. An attacker controlling both
the policy and review can fabricate provenance. This wrapper is not a
signature or sandbox and never authorizes engineering release. Use a trusted,
immutable local artifact directory. The existing screen remains available for
backwards compatibility and must not be advertised as verified mode.

Tests use the actual TIS-01 archived AG-01 recheck and failed BEM scores.
Negative mutations deliberately exercise gate behavior and are not new
scientific measurements. Run python -m unittest discover -s tests
-p test_industrial_verified.py -v from TensorBench root.
