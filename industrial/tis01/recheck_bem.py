"""Recompute zero-speed drift scores from the pinned BEM evidence, not a solver rerun."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

BLOBS = {
    "trials.csv": "7303cfa7cde742eed9dd0ecc8e963b7cf56d3174",
    "drift_tensorbem.csv": "b41b463ea4cae6f42010102eba4db457f8fc7b2b",
    "drift_tensorbem_scores.csv": "e147a213934b6f29dca5766c674c9a1a7cc0bb4c",
}


def recheck(directory):
    def rows(name):
        data = (directory / name).read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if blob != BLOBS[name]:
            raise ValueError(f"pinned Git blob mismatch: {name}")
        return list(csv.DictReader(data.decode().splitlines()))
    trials = rows("trials.csv")
    predictions = rows("drift_tensorbem.csv")
    scores = rows("drift_tensorbem_scores.csv")
    results = []
    for hull, count in (("III", 13), ("IV", 7)):
        observed = [x for x in trials if x["source_table"] == "10" and x["hull"] == hull]
        if len(observed) != count:
            raise ValueError("incomplete experiment series")
        scale = max(abs(float(x["observed"])) for x in observed)
        for panels in (264, 480, 760):
            pred_rows = [x for x in predictions if x["hull"] == hull and int(x["panels"]) == panels]
            pred = {float(x["lambda_L"]): float(x["free"]) for x in pred_rows}
            if len(pred_rows) != len(pred):
                raise ValueError("duplicate prediction")
            errors = [(pred[float(x["lambda_L"])] - float(x["observed"])) / scale for x in observed]
            nrms = math.sqrt(math.fsum(e * e for e in errors) / count)
            nmax = max(map(abs, errors))
            expected, = [x for x in scores if x["hull"] == hull and int(x["panels"]) == panels]
            for key, val in (("nrms", nrms), ("nmax", nmax)):
                if not math.isclose(val, float(expected[key]), rel_tol=1e-13, abs_tol=1e-15):
                    raise ValueError("archived scoring mismatch")
            # The original gate also checks peak position. These two failures
            # alone are sufficient to reject; never infer a pass without peak.
            results.append(dict(hull=hull, panels=panels, trials=count, nrms=nrms,
                                nmax=nmax, verdict="fail" if nrms > .20 or nmax > .40 else "withheld"))
    return {"revision": "f2c5a2b57f9efcc105aa28620bc835131913ccb7",
            "kind": "independent_archived_metric_recheck", "solver_rerun": False,
            "limits": {"nrms": .20, "nmax": .40}, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(recheck(parser.parse_args().directory), indent=2, allow_nan=False))
