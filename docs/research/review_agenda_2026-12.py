#!/usr/bin/env python3
"""Ledger dedup check for docs/research/agenda_2026-12.json (anchor RV-VISION-A1).

Read-only. For each agenda item it searches:
  1. the platform benchmark-case ledger snapshot of 2026-12-28 (a JSON list of
     case records with fields code / repo / title / physics / phase / ...), and
  2. the sibling solver repos' benchmarks/ directories (directory names only),
for cases that overlap with the item's physics. It prints a per-item summary
and writes a machine-readable result file.

No ledger text is copied into the repository: the output records only case
codes, repos, phases and keyword-hit lists.

Usage:
  python3 docs/research/review_agenda_2026-12.py \
      --ledger <path-to-ledger-snapshot.json> \
      --ecosystem <path-to-sibling-repos-root> \
      --out docs/research/review_agenda_2026-12.ledger.json

Exit code 0 on success.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

AGENDA = "docs/research/agenda_2026-12.json"

# Reviewer-defined keyword sets per agenda item, derived from each item's
# hypothesis / benchmark_anchor. "strong" keywords are specific enough that a
# single hit already indicates overlap; "weak" keywords need a second hit.
KEYWORDS: dict[str, dict[str, list[str]]] = {
    "AG-01-RESISTANCE-HONEST-TOL": {
        "strong": ["suboff", "dtmb", "kvlcc", "ittc-78", "ittc78"],
        "weak": ["resistance", "ship", "hull", "friction", "wave-making"],
    },
    "AG-02-BEM-ADDED-MASS-CANON": {
        "strong": ["added-mass", "added_mass"],
        "weak": ["cylinder", "potential", "translating", "bem"],
    },
    "AG-03-FEM-WINKLER-HETENYI": {
        "strong": ["hetenyi", "winkler"],
        "weak": ["plate", "foundation", "elastic", "deflection"],
    },
    "AG-04-LBM-SPHERE-DRAG": {
        "strong": ["schiller", "naumann", "morsi", "alexander"],
        "weak": ["sphere", "drag", "cd", "lbm", "reynolds"],
    },
    "AG-05-ADNUM-PROMOTE": {
        "strong": ["adnum", "jvp", "adjoint", "differentiat"],
        "weak": ["derivative", "jacobian", "finite-difference", "fd"],
    },
    "AG-06-DEM-DIRECT-SHEAR": {
        "strong": ["direct-shear", "direct_shear", "shear-box"],
        "weak": ["shear", "friction", "mu", "dem", "granular"],
    },
    "AG-07-FVM-VOF-TWOPHASE": {
        "strong": ["hysing", "zalesak"],
        "weak": ["bubble", "vof", "two-phase", "twophase", "rise", "advection"],
    },
    "AG-08-BEM-WIGLEY-MICHELL": {
        "strong": ["wigley", "michell"],
        "weak": ["wave", "resistance", "kochin", "hull"],
    },
    "AG-09-DEVICE-ENV-CAPTURE": {
        "strong": ["device-portable", "device_env", "env-capture"],
        "weak": ["stencil", "gpu", "device", "precision", "portable"],
    },
    "AG-10-LBM-SCALING-AMR": {
        "strong": ["weak-scaling", "weak_scaling", "scaling-amr"],
        "weak": ["scaling", "amr", "adaptive", "lbm", "strong"],
    },
    "AG-11-AGENTBENCH-FIRST-RUN": {
        "strong": ["agentbench", "poisson-mms", "mms"],
        "weak": ["poisson", "convergence", "leaderboard", "task"],
    },
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def score(text: str, strong: list[str], weak: list[str]) -> list[str]:
    """Return the list of distinct keywords found in text."""
    t = norm(text)
    hits = []
    for k in strong + weak:
        if norm(k) in t:
            hits.append(k)
    return hits


def is_overlap(hits: list[str], strong: list[str], weak: list[str]) -> bool:
    if any(h in strong for h in hits):
        return True
    return len([h for h in hits if h in weak]) >= 2


def ledger_matches(items: list[dict], strong: list[str], weak: list[str]) -> list[dict]:
    out = []
    for c in items:
        text = " ".join(str(c.get(f, "")) for f in ("code", "title", "physics"))
        hits = score(text, strong, weak)
        if is_overlap(hits, strong, weak):
            out.append({
                "code": c.get("code"),
                "repo": c.get("repo"),
                "phase": c.get("phase"),
                "hits": hits,
            })
    out.sort(key=lambda m: (-len(m["hits"]), m["code"] or ""))
    return out


def sibling_benchmarks(root: str, repo: str, strong: list[str], weak: list[str]) -> dict:
    res = {"repo": repo, "snapshot_time": None, "matches": [], "scanned": False}
    bdir = os.path.join(root, repo, "benchmarks")
    if not os.path.isdir(bdir):
        return res
    res["scanned"] = True
    try:
        p = subprocess.run(
            ["git", "-C", os.path.join(root, repo), "log", "-1",
             "--format=%cI", "origin/main"],
            capture_output=True, text=True, timeout=30)
        res["snapshot_time"] = p.stdout.strip() or None
    except Exception:
        res["snapshot_time"] = None
    for name in sorted(os.listdir(bdir)):
        if not os.path.isdir(os.path.join(bdir, name)):
            continue
        hits = score(name, strong, weak)
        if is_overlap(hits, strong, weak):
            res["matches"].append({"code": name, "hits": hits})
    return res


def suggested_status(ledger: list[dict], sibling: dict) -> str:
    if not ledger and not sibling.get("scanned"):
        return "UNCHECKED"
    done = [m for m in ledger if m["phase"] == "done"]
    if done or sibling.get("matches"):
        return "OVERLAP"
    if ledger:
        return "PARTIAL"
    return "NOVEL"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--ecosystem", required=True)
    ap.add_argument("--agenda", default=AGENDA)
    ap.add_argument("--out", default="docs/research/review_agenda_2026-12.ledger.json")
    args = ap.parse_args(argv)

    ledger = json.load(open(args.ledger, encoding="utf-8"))
    agenda = json.load(open(args.agenda, encoding="utf-8"))["items"]

    results = []
    for it in agenda:
        iid = it["id"]
        kw = KEYWORDS.get(iid, {"strong": [], "weak": []})
        lm = ledger_matches(ledger, kw["strong"], kw["weak"])
        sm = sibling_benchmarks(args.ecosystem, it.get("target_repo") or "",
                                kw["strong"], kw["weak"])
        status = suggested_status(lm, sm)
        results.append({
            "id": iid,
            "type": it.get("type"),
            "target_repo": it.get("target_repo"),
            "keywords": kw,
            "ledger_matches": lm,
            "sibling_benchmarks": sm,
            "suggested_status": status,
        })
        print(f"{iid} [{status}] ledger={len(lm)} sibling={len(sm['matches'])}")
        for m in lm[:6]:
            print(f"   L {m['code']} ({m['repo']}, {m['phase']}) hits={m['hits']}")
        for m in sm["matches"][:6]:
            print(f"   S {m['code']} hits={m['hits']}")

    out = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ledger_snapshot": "the platform benchmark-case ledger snapshot of 2026-12-28",
        "note": "codes/repos/phases only; no ledger text copied into the repository",
        "items": results,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
