"""Tests for the computed wave-making resistance coefficient (W1-AG-01).

The resistance workload previously took Cw as a command-line constant, so the
wave-resistance term could not be traced to geometry or speed.  These tests
guard the replacement: a Michell thin-ship implementation driven by
(L, B, T, Cb, S, V), with closed-form validation of its Fourier transform,
Froude-number scaling invariants and a CLI check that the default path really
computes Cw instead of using a constant.
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
WORKLOAD_PATH = ROOT / "benchmarks" / "workloads" / "resistance_ittc78.py"

_spec = importlib.util.spec_from_file_location("resistance_ittc78", WORKLOAD_PATH)
resistance = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(resistance)

G = 9.80665

CASES = {
    "suboff": dict(L=4.356, B=0.508, T=0.254, Cb=0.556, S=4.576, V=1.314, nu=1.139e-6,
                   form_factor=1.050, Ca=0.0004),
    "dtmb5415": dict(L=5.720, B=0.756, T=0.244, Cb=0.500, S=4.920, V=2.196, nu=1.139e-6,
                     form_factor=1.200, Ca=0.0004),
    "kvlcc2": dict(L=7.2786, B=1.2131, T=0.3206, Cb=0.8098, S=9.438, V=1.179, nu=1.139e-6,
                   form_factor=1.250, Ca=0.0004),
}


def _cw(case: dict, **kwargs) -> float:
    return resistance.wave_resistance_coefficient(
        L=case["L"], B=case["B"], T=case["T"], Cb=case["Cb"],
        V=case["V"], S=case["S"], **kwargs,
    )


def test_waterline_shape_reproduces_block_coefficient():
    """Cb = a + (1 - a) / (m + 1) for the declared waterline family."""
    for cb in (0.20, 0.3333, 0.45, 0.50, 0.556, 0.65, 0.8098, 0.90):
        a, m = resistance.waterline_shape(cb)
        assert 0.0 <= a < 1.0
        assert m > 0.0
        assert a + (1.0 - a) / (m + 1.0) == pytest.approx(cb, rel=1e-12), cb


def test_waterline_shape_rejects_unphysical_block_coefficient():
    for bad in (0.0, -0.2, 1.0, 1.3):
        with pytest.raises(ValueError):
            resistance.waterline_shape(bad)


def test_fourier_transform_closed_form_matches_numerical_quadrature():
    """The m=2 closed form must agree with the quadrature branch it replaces."""
    for beta, a in ((0.5, 0.0), (1.0, 0.25), (5.0, 0.3), (20.0, 0.5), (60.0, 0.2)):
        analytic = resistance._fourier_slope_imag(beta, a, 2.0)
        numeric = resistance._fourier_slope_imag(beta, a, 2.0 + 1e-11, n=2000)
        assert analytic == pytest.approx(numeric, rel=1e-6, abs=1e-12), (beta, a)


def test_wave_resistance_is_positive_and_of_order_1e_3():
    """Magnitude and sign: non-zero, positive, and not absurdly large."""
    for name, case in CASES.items():
        cw = _cw(case)
        assert cw > 0.0, name
        assert 1e-5 < cw < 5e-2, (name, cw)


def test_froude_scaling_invariance():
    """Cw depends only on Fn and dimensionless hull ratios (Froude scaling)."""
    case = CASES["dtmb5415"]
    base = _cw(case)
    lam = 2.0
    scaled = resistance.wave_resistance_coefficient(
        L=case["L"] * lam, B=case["B"] * lam, T=case["T"] * lam,
        Cb=case["Cb"], V=case["V"] * math.sqrt(lam), S=case["S"] * lam ** 2,
    )
    assert scaled == pytest.approx(base, rel=1e-6)


def test_wave_resistance_vanishes_at_low_froude_number_and_grows_with_speed():
    """Low-Fn limit decays; wave resistance grows strongly towards the hump."""
    L, B, T, Cb, S = 5.0, 0.5, 0.25, 0.5, 0.625

    def cw_at(fn: float) -> float:
        v = fn * math.sqrt(G * L)
        return resistance.wave_resistance_coefficient(L=L, B=B, T=T, Cb=Cb, V=v, S=S)

    cw_small = cw_at(0.02)
    cw_low = cw_at(0.05)
    cw_mid = cw_at(0.20)
    assert cw_small > 0.0
    assert cw_small < 1e-4
    assert cw_low > cw_small
    assert cw_mid > cw_low
    # not a constant: two speeds differ by orders of magnitude
    assert cw_mid / cw_small > 100.0


def test_quadrature_convergence_for_benchmark_cases():
    """Default resolution agrees with a refined grid to better than 1e-3."""
    for name, case in CASES.items():
        coarse = _cw(case)
        fine = _cw(case, nx=1600, ntheta=640)
        assert abs(coarse - fine) / coarse < 1e-3, name


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        resistance.wave_resistance_coefficient(L=-1.0, B=0.5, T=0.25, Cb=0.5, V=1.0, S=1.0)
    with pytest.raises(ValueError):
        resistance.wave_resistance_coefficient(L=5.0, B=0.5, T=0.25, Cb=1.5, V=1.0, S=1.0)
    with pytest.raises(ValueError):
        resistance.wave_resistance_coefficient(L=5.0, B=0.5, T=0.25, Cb=0.5, V=1.0, S=1.0, nx=3)
    with pytest.raises(ValueError):
        resistance.wave_resistance_coefficient(L=5.0, B=0.5, T=0.25, Cb=0.5, V=1.0, S=1.0, ntheta=5)


def _run_workload(case: dict, out: Path, extra: list[str]) -> dict:
    cmd = [
        sys.executable, str(WORKLOAD_PATH),
        "--L", str(case["L"]), "--B", str(case["B"]), "--T", str(case["T"]),
        "--Cb", str(case["Cb"]), "--S", str(case["S"]), "--V", str(case["V"]),
        "--nu", str(case["nu"]), "--form_factor", str(case["form_factor"]),
        "--Ca", str(case["Ca"]), "--case_id", out.stem, "--output", str(out),
        *extra,
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60)
    return json.loads(out.read_text(encoding="utf-8"))


def test_workload_default_computes_cw_and_override_is_opt_in(tmp_path):
    """Without --Cw the workload computes Cw; --Cw 0 still overrides for compat."""
    case = CASES["dtmb5415"]
    computed = _run_workload(case, tmp_path / "computed.json", [])
    overridden = _run_workload(case, tmp_path / "override.json", ["--Cw", "0.0"])

    expected_cw = _cw(case)
    assert computed["Cw"] == pytest.approx(expected_cw, rel=1e-12)
    assert computed["Cw"] > 0.0
    assert overridden["Cw"] == 0.0
    # Ct must move with the computed Cw, not with a fixed constant
    assert computed["Ct"] - overridden["Ct"] == pytest.approx(expected_cw, rel=1e-12)


# ---------------------------------------------------------------------------
# Acceptance contract of the three resistance cases (W1-AG-01)
# ---------------------------------------------------------------------------
def _load_spec(name: str) -> dict:
    return json.loads(
        (ROOT / "benchmarks" / "cases" / name / "spec.json").read_text(encoding="utf-8")
    )


def _load_verdict(name: str) -> dict:
    return json.loads(
        (ROOT / "benchmarks" / "cases" / name / "verdict.json").read_text(encoding="utf-8")
    )


def test_acceptance_threshold_is_exactly_15pct_relative_error():
    """Ct criterion == Ct_exp * 1.15 and reference.tolerance_pct == 15."""
    for name in CASES:
        spec = _load_spec(name)
        ref = spec["acceptance"]["reference"]
        assert ref["tolerance_pct"] == 15, name
        ct_criteria = [c for c in spec["acceptance"]["criteria"] if c["metric"] == "Ct"]
        assert len(ct_criteria) == 1, name
        criterion = ct_criteria[0]
        assert criterion["comparator"] == "<=", name
        assert criterion["threshold"] == pytest.approx(
            ref["Ct_exp"] * (1.0 + ref["tolerance_pct"] / 100.0), rel=1e-12
        ), name
        assert (criterion["threshold"] - ref["Ct_exp"]) / ref["Ct_exp"] == pytest.approx(
            0.15, rel=1e-12
        ), name


def test_workload_command_no_longer_passes_a_constant_cw():
    for name in CASES:
        command = _load_spec(name)["workload"]["command"]
        assert "--Cw" not in command, name


def test_verdict_records_agree_with_spec_criterion():
    """Each committed verdict.json must be consistent with its spec and threshold."""
    for name in CASES:
        spec = _load_spec(name)
        verdict = _load_verdict(name)
        ref = spec["acceptance"]["reference"]
        ct_criterion = [c for c in spec["acceptance"]["criteria"] if c["metric"] == "Ct"][0]
        assert verdict["case"] == name
        assert verdict["ct_exp"] == ref["Ct_exp"]
        assert verdict["tolerance_pct"] == 15
        assert verdict["ct_threshold"] == pytest.approx(ct_criterion["threshold"], rel=1e-12)
        assert verdict["rel_error"] == pytest.approx(
            (verdict["ct_got"] - verdict["ct_exp"]) / verdict["ct_exp"], rel=1e-12
        )
        expected = "PASS" if abs(verdict["rel_error"]) <= 0.15 else "honest-FAIL"
        assert verdict["verdict"] == expected
        # verdict must match what the spec criterion itself would decide
        assert (verdict["verdict"] == "PASS") == (verdict["ct_got"] <= ct_criterion["threshold"])
