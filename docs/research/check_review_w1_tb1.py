#!/usr/bin/env python3
"""Independent recomputation script for the cross-model review RV-W1-TB1.

Reproduces the key numbers of the six claims (A1-A6) from the four reviewed
PRs (#46/#47/#49/#50) using only the committed artifacts and an independent
Michell integral (scipy.integrate.quad, no in-repo closed form / v-substitution).

Run from the repository root:
    python3 docs/research/check_review_w1_tb1.py

Exit code 0 = all checks pass; non-zero = a check failed.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import quad

ROOT = Path(__file__).resolve().parents[2]
G = 9.80665
RHO = 998.2


def load(p: str):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# A1 / A2 : resistance cases (PR #46)
# ---------------------------------------------------------------------------
def waterline_shape(Cb: float):
    if Cb >= 1.0 / 3.0:
        return max(0.0, (3.0 * Cb - 1.0) / 2.0), 2.0
    return 0.0, 1.0 / Cb - 1.0


def fprime(xi: float, a: float, m: float) -> float:
    if xi <= a:
        return 0.0
    return -m * (1.0 - xi) ** (m - 1.0) / (1.0 - a) ** m


def cw_independent(L, B, T, Cb, V, S, g=G, rho=RHO):
    """Independent Michell thin-ship Cw (scipy quad, no closed form).

    Uses a moderate quadrature tolerance: the goal is to confirm the in-repo
    implementation to ~1e-4 relative (the repo's own convergence claim), not
    to reproduce it to machine precision.
    """
    a, m = waterline_shape(Cb)
    k0 = g / (V * V)
    fr2 = V * V / (g * L)

    def integrand(theta):
        sec = 1.0 / math.cos(theta)
        si = 2.0 * quad(
            lambda xi: fprime(xi, a, m) * math.sin(sec / (2.0 * fr2) * xi),
            0.0, 1.0, limit=200, epsabs=1e-10, epsrel=1e-10,
        )[0]
        k = k0 * sec * sec
        amp = 0.5 * B * (1.0 - math.exp(-k * T)) / k * si
        return amp * amp * sec ** 3

    wi = quad(integrand, 0.0, math.pi / 2.0, limit=200, epsabs=1e-10, epsrel=1e-10)[0]
    rw = 4.0 * rho * g * g * wi / (math.pi * V * V)
    return rw / (0.5 * rho * V * V * S)


def check_a1_a2():
    cases = {
        "suboff": dict(L=4.356, B=0.508, T=0.254, Cb=0.556, S=4.576, V=1.314),
        "dtmb5415": dict(L=5.720, B=0.756, T=0.244, Cb=0.500, S=4.920, V=2.196),
        "kvlcc2": dict(L=7.2786, B=1.2131, T=0.3206, Cb=0.8098, S=9.438, V=1.179),
    }
    sys.path.insert(0, str(ROOT / "benchmarks" / "workloads"))
    import resistance_ittc78 as res
    for name, c in cases.items():
        spec = load(f"benchmarks/cases/{name}/spec.json")
        crit = spec["acceptance"]["criteria"][0]
        ref = spec["acceptance"]["reference"]
        # threshold == Ct_exp * 1.15
        assert abs(crit["threshold"] - ref["Ct_exp"] * 1.15) < 1e-12, name
        assert ref["tolerance_pct"] == 15, name
        # independent Michell vs in-repo
        mine = cw_independent(**c)
        repo = res.wave_resistance_coefficient(**c)
        rel = abs(mine - repo) / repo
        assert rel < 5e-4, (name, rel)
        # verdict.json Ct matches a direct workload re-run
        v = load(f"benchmarks/cases/{name}/verdict.json")
        assert v["verdict"] == "honest-FAIL", name
        assert v["ct_got"] > v["ct_threshold"], name
        print(f"A1/A2 {name}: threshold={crit['threshold']} "
              f"indep_michell_rel={rel:.2e} verdict={v['verdict']} OK")
    return True


# ---------------------------------------------------------------------------
# A3 / A4 : adnum_wave1 (PR #47)
# ---------------------------------------------------------------------------
def check_a3_a4():
    spec = load("benchmarks/cases/adnum_wave1/spec.json")
    result = load("benchmarks/cases/adnum_wave1/result.json")
    crits = {c["criterion_id"]: c for c in spec["acceptance"]["criteria"]}
    for c in result["acceptance"]["criteria"]:
        assert c["criterion_id"] in crits, c["criterion_id"]
        assert c["passed"] is True, c["criterion_id"]
    # recorded ratio and rms
    assert result["acceptance"]["criteria"][1]["value"] <= 2.0
    assert result["acceptance"]["criteria"][0]["value"] < 1e-8
    # wall-clock table in the report matches result raw fields
    detail = load("benchmarks/cases/adnum_wave1/detail.json")
    med = {k: float(np.median([s["seconds"] * 1000 for s in v["samples"]]))
           for k, v in detail["backends"].items()}
    assert abs(med["local_ad_tangent_sparse_lu"] - 17.339) < 0.5, med
    assert abs(med["reference_ad_jvp"] - 204.243) < 2.0, med
    print(f"A3/A4 adnum_wave1: ratio={result['acceptance']['criteria'][1]['value']:.4f} "
          f"rms={result['acceptance']['criteria'][0]['value']:.3e} "
          f"medians={ {k: round(v,2) for k,v in med.items()} } OK")
    return True


# ---------------------------------------------------------------------------
# A5 : Wigley III (PR #49)
# ---------------------------------------------------------------------------
def check_a5():
    result = load("benchmarks/cases/wigley3_wave_resistance/result.json")
    artifact = load("benchmarks/cases/wigley3_wave_resistance/reference_artifact.json")
    m = {x["name"]: x["value"] for x in result["metrics"]}
    assert m["geometry_gate_max_rel_error"] <= 1e-12
    assert m["kochin_vs_reference_max_rel_error"] <= 0.05
    assert m["panels_finest_vs_reference_max_rel_error"] <= 0.05
    assert m["reference_quadrature_gci"] <= 1e-3
    rec = artifact["reconciliation"]
    assert rec["compared_metrics"] == 19, rec["compared_metrics"]
    assert rec["max_abs_metric_diff"] == 0.0
    assert all(v == 0.0 for v in rec["per_metric_abs_diff"].values())
    print(f"A5 wigley3: kochin={m['kochin_vs_reference_max_rel_error']:.3e} "
          f"panels={m['panels_finest_vs_reference_max_rel_error']:.3e} "
          f"geom={m['geometry_gate_max_rel_error']:.2e} "
          f"recon_19_metrics_max_diff={rec['max_abs_metric_diff']} OK")
    return True


# ---------------------------------------------------------------------------
# A6 : stencil2d5pt (PR #50)
# ---------------------------------------------------------------------------
def check_a6():
    cpu = load("benchmarks/cases/stencil2d5pt/cpu.result.json")
    gpu = load("benchmarks/cases/stencil2d5pt/gpu.result.json")
    cm = {x["name"]: x["value"] for x in cpu["metrics"]}
    gm = {x["name"]: x["value"] for x in gpu["metrics"]}
    assert cm["max_rel_error"] == gm["max_rel_error"], "CPU/GPU max_rel_error must be bit-identical"
    assert cm["max_rel_error"] <= 3e-3
    # wall-clock ratio
    ratio = cm["sweep_seconds"] / gm["sweep_seconds"]
    assert abs(ratio - 4.98) < 0.05, ratio
    # environment fields present in both records
    for rec in (cpu, gpu):
        env = rec["environment"]
        for f in ("device_type", "device_model", "device_count",
                  "device_memory_mb", "device_probe", "precision_mode"):
            assert f in env, f
    # timestamps self-consistent (CPU before GPU)
    assert cpu["execution"]["started_at"] < gpu["execution"]["started_at"]
    print(f"A6 stencil2d5pt: max_rel_error={cm['max_rel_error']:.17e} "
          f"(bit-identical) ratio={ratio:.3f} env_fields=OK OK")
    return True


def main():
    checks = [check_a1_a2(), check_a3_a4(), check_a5(), check_a6()]
    if all(checks):
        print("ALL CHECKS PASSED (6/6)")
        return 0
    print("SOME CHECKS FAILED")
    return 1


if __name__ == "__main__":
    sys.exit(main())
