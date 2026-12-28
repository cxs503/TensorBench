#!/usr/bin/env python3
"""Resistance coefficient calculator using ITTC-1978 method.

Computes total resistance coefficient Ct for a given ship geometry and speed
using the ITTC-1978 performance prediction method:

    Ct = (1+k)*Cf + Cw + Ca

Where:
    Cf = 0.075 / (log10(Re) - 2)^2   (ITTC-1957 friction line)
    Re = V * L / nu                   (Reynolds number)
    (1+k) = form factor (Holtrop or user-specified)
    Cw = wave-making resistance coefficient, computed from the hull geometry
         and speed via `wave_resistance_coefficient()` (Michell thin-ship
         theory, see its docstring) unless an explicit `--Cw` override is given
    Ca = correlation allowance (typically 0.0004 for model scale)

By default Cw is derived from (L, B, T, Cb, S, V); `--Cw` is kept as an
optional override for backwards compatibility and sensitivity studies.

Usage:
    python resistance_ittc78.py \
        --L 5.720 --B 0.756 --T 0.244 --Cb 0.500 --S 4.920 \
        --V 2.196 --nu 1.139e-6 --form_factor 1.200 \
        --Ca 0.0004 --case_id dtmb5415 \
        --output metrics.json

An explicit `--Cw <value>` may still be supplied to override the computed
wave resistance coefficient (e.g. `--Cw 0` for a fully submerged hull).

All lengths in meters, speed in m/s, nu in m²/s.
"""
import argparse
import json
import math
import sys
from pathlib import Path


def ittc1957_cf(reynolds: float) -> float:
    """ITTC-1957 friction line: Cf = 0.075 / (log10(Re) - 2)^2."""
    if reynolds <= 0:
        raise ValueError(f"Reynolds number must be positive, got {reynolds}")
    log_re = math.log10(reynolds)
    return 0.075 / (log_re - 2.0) ** 2



GRAVITY = 9.80665
WATER_DENSITY = 998.2


def waterline_shape(Cb: float) -> tuple:
    """Return the waterline-shape parameters ``(a, m)`` for a block coefficient.

    The hull is represented as a wall-sided prismatic body whose waterline
    half-breadth is

        y(x) = (B/2) * f(2x/L),   x in [-L/2, L/2],
        f(xi) = 1                          for |xi| <= a
        f(xi) = ((1 - |xi|) / (1 - a))**m  for a < |xi| <= 1

    so that the block coefficient is ``Cb = a + (1 - a) / (m + 1)``.  The
    taper exponent ``m`` is fixed at 2 (quadratic taper, zero waterline slope
    at the perpendiculars) and the parallel-middle-body fraction ``a`` carries
    the block coefficient: ``a = (3*Cb - 1)/2``.  For ``Cb < 1/3`` the middle
    body vanishes (``a = 0``) and the exponent is raised instead
    (``m = 1/Cb - 1``) so that the same Cb relation still holds.
    """
    if not 0.0 < Cb < 1.0:
        raise ValueError(f"Block coefficient must lie in (0, 1), got {Cb}")
    if Cb >= 1.0 / 3.0:
        return max(0.0, (3.0 * Cb - 1.0) / 2.0), 2.0
    return 0.0, 1.0 / Cb - 1.0


def _fourier_slope_imag(beta: float, a: float, m: float, n: int = 400) -> float:
    """Imaginary part of the half-breadth slope Fourier transform.

    Returns Im[int_{-1}^{1} f'(xi) exp(i*beta*xi) dxi].  Because f' is odd and
    sin is odd, this equals ``2 * int_0^1 f'(xi) sin(beta*xi) dxi``.

    For the quadratic taper (m = 2) the transform has the closed form

        2 * int_0^1 f'(xi) sin(beta*xi) dxi
            = -4 * [cos(beta*a)/c + (sin(beta*a) - sin(beta))/c**2],
        c = beta * (1 - a)

    which is used directly (exact at any Fn).  For other exponents the integral
    is mapped onto the taper variable ``s = (1-xi)/(1-a)`` so that the integrand
    is smooth on [0, 1], then evaluated with composite Simpson.
    """
    if abs(m - 2.0) < 1e-12:
        c = beta * (1.0 - a)
        if c <= 0.0:
            return 0.0
        return -4.0 * (
            math.cos(beta * a) / c + (math.sin(beta * a) - math.sin(beta)) / (c * c)
        )
    h = 1.0 / n
    total = 0.0
    for i in range(n + 1):
        s = i * h
        if i == 0:
            value = 0.0
        else:
            xi = 1.0 - (1.0 - a) * s
            value = (s ** (m - 1.0)) * math.sin(beta * xi)
        weight = 1.0 if i in (0, n) else (4.0 if i % 2 == 1 else 2.0)
        total += weight * value
    integral = total * h / 3.0
    return -2.0 * m * integral


def _theta_integral(integrand, n: int = 320) -> float:
    """Integrate ``integrand(theta)`` over theta in [0, pi/2].

    Substitutes ``u = tan(theta)`` and ``v = u / (1 + u)`` so that the
    integrable endpoint behaviour at theta -> pi/2 becomes a smooth decay on
    v in [0, 1] (the integrand is exactly zero in the limit).
    """
    h = 1.0 / n
    total = 0.0
    for i in range(n + 1):
        v = i * h
        if i == n:
            value = 0.0
        else:
            u = v / (1.0 - v)
            theta = math.atan(u)
            dtheta_dv = 1.0 / ((1.0 + u * u) * (1.0 - v) ** 2)
            value = integrand(theta) * dtheta_dv
        weight = 1.0 if i in (0, n) else (4.0 if i % 2 == 1 else 2.0)
        total += weight * value
    return total * h / 3.0


def wave_resistance_coefficient(
    L: float, B: float, T: float, Cb: float, V: float, S: float,
    g: float = GRAVITY, rho: float = WATER_DENSITY,
    nx: int = 400, ntheta: int = 320,
) -> float:
    """Deep-water wave-making resistance coefficient Cw by Michell thin-ship theory.

    Method
    ------
    Michell's thin-ship integral (Michell, J.H., "The wave-resistance of a
    ship", Philosophical Magazine 45, 1898, pp. 106-123; standard textbook
    form in Newman, J.N., "Marine Hydrodynamics", MIT Press, 1977, ch. 6;
    Tuck, E.O., "The wave resistance of ships", Advances in Applied
    Mechanics, 1989):

        Rw = (4 * rho * g**2 / (pi * V**2))
             * integral_0^{pi/2} |A(theta)|**2 * sec(theta)**3 dtheta
        A(theta) = integral_S y_x * exp(k*z) * exp(i*k0*x*sec(theta)) dz dx
        k0 = g / V**2,   k = k0 * sec(theta)**2

    with the ship centreplane at y = 0, x along the hull, z = 0 the mean
    water surface (z <= 0 below it) and y_x the half-breadth slope.  The
    coefficient is normalized as Cw = Rw / (0.5 * rho * V**2 * S).

    Hull-form assumption
    --------------------
    Only the main dimensions (L, B, T, Cb) and the wetted surface S are
    supplied, so the hull is modelled as a wall-sided prismatic body whose
    waterline taper carries Cb (see `waterline_shape`): parallel middle body
    of fraction ``a = (3*Cb - 1)/2`` plus quadratic (zero-slope) end tapers,
    depth-independent half-breadth over the draft T.  Bulbs, transoms,
    appendages and longitudinal distribution of volume beyond Cb are not
    represented; the result therefore depends on this assumed waterline
    shape, not only on the four parameters.

    Applicability and limitations
    -----------------------------
    * Steady, inviscid, deep-water free-surface flow; linear (thin-ship)
      theory: best for slender hulls (B/L <~ 0.15) at moderate to high Froude
      numbers; known to over-predict wave resistance near the hump region
      (Fn ~ 0.3-0.4) and for full hulls where wave breaking and the bow wave
      of a real hull (bulbous bow) are absent.
    * The model is a surface-piercing waterline: for fully submerged bodies
      (e.g. submarines) free-surface wave resistance is physically negligible
      and this estimate does not apply — pass `--Cw 0` explicitly for such
      geometries.
    * The integral is evaluated numerically (composite Simpson in the
      taper variable and in the mapped theta range); default resolutions
      converge the three benchmark cases to better than 1e-3 relative.

    Parameters
    ----------
    L, B, T, Cb : float
        Length, beam, draft (m) and block coefficient (0 < Cb < 1).
    V : float
        Speed (m/s).
    S : float
        Wetted surface area (m^2) used to normalize Cw.
    g, rho : float
        Gravity (m/s^2) and water density (kg/m^3).
    nx, ntheta : int
        Simpson sub-interval counts for the taper and angle integrals.

    Returns
    -------
    float
        Wave-making resistance coefficient Cw (dimensionless).
    """
    for name, value in (("L", L), ("B", B), ("T", T), ("V", V), ("S", S)):
        if value <= 0:
            raise ValueError(f"{name} must be positive, got {value}")
    if nx < 2 or nx % 2 != 0:
        raise ValueError(f"nx must be an even integer >= 2, got {nx}")
    if ntheta < 2 or ntheta % 2 != 0:
        raise ValueError(f"ntheta must be an even integer >= 2, got {ntheta}")

    a, m = waterline_shape(Cb)
    k0 = g / (V * V)
    froude_sq = V * V / (g * L)

    def integrand(theta: float) -> float:
        sec = 1.0 / math.cos(theta)
        beta = sec / (2.0 * froude_sq)   # k0 * sec(theta) * L / 2
        slope_imag = _fourier_slope_imag(beta, a, m, nx)
        k = k0 * sec * sec
        depth_factor = -math.expm1(-k * T) / k
        amplitude = 0.5 * B * depth_factor * slope_imag
        return amplitude * amplitude * sec ** 3

    wave_integral = _theta_integral(integrand, ntheta)
    rw = 4.0 * rho * g * g * wave_integral / (math.pi * V * V)
    return rw / (0.5 * rho * V * V * S)

def compute_resistance(
    L: float, B: float, T: float, Cb: float, S: float,
    V: float, nu: float, form_factor: float, Cw: float,
    Ca: float, rho: float = 998.2
) -> dict:
    """Compute resistance coefficients using ITTC-1978 method.

    Returns dict with all intermediate and final values.
    """
    # Reynolds number
    Re = V * L / nu

    # Friction coefficient (ITTC-1957)
    Cf = ittc1957_cf(Re)

    # Froude number
    g = 9.80665
    Fn = V / math.sqrt(g * L)

    # Total resistance coefficient (model scale)
    # Ct = (1+k)*Cf + Cw + Ca
    Ct = form_factor * Cf + Cw + Ca

    # Frictional resistance coefficient component
    Cfv = form_factor * Cf

    # Total resistance in Newtons
    q = 0.5 * rho * V ** 2  # dynamic pressure
    Rt = Ct * q * S

    return {
        "Re": Re,
        "Fn": Fn,
        "Cf": Cf,
        "Cw": Cw,
        "Ca": Ca,
        "form_factor": form_factor,
        "Ct": Ct,
        "Cfv": Cfv,
        "Rt_N": Rt,
        "q_Pa": q,
        "L_m": L,
        "B_m": B,
        "T_m": T,
        "Cb": Cb,
        "S_m2": S,
        "V_ms": V,
        "nu_m2s": nu,
        "rho_kgm3": rho,
    }


def main():
    parser = argparse.ArgumentParser(description="ITTC-1978 resistance coefficient calculator")
    parser.add_argument("--L", type=float, required=True, help="Length (m)")
    parser.add_argument("--B", type=float, required=True, help="Beam (m)")
    parser.add_argument("--T", type=float, required=True, help="Draft (m)")
    parser.add_argument("--Cb", type=float, required=True, help="Block coefficient")
    parser.add_argument("--S", type=float, required=True, help="Wetted surface area (m²)")
    parser.add_argument("--V", type=float, required=True, help="Speed (m/s)")
    parser.add_argument("--nu", type=float, default=1.139e-6, help="Kinematic viscosity (m²/s), default fresh water 15°C")
    parser.add_argument("--form_factor", type=float, required=True, help="Form factor (1+k)")
    parser.add_argument(
        "--Cw", type=float, default=None,
        help="Wave resistance coefficient override; if omitted, Cw is computed "
             "from geometry and speed (Michell thin-ship theory)",
    )
    parser.add_argument("--Ca", type=float, default=0.0004, help="Correlation allowance")
    parser.add_argument("--rho", type=float, default=998.2, help="Water density (kg/m³)")
    parser.add_argument("--case_id", type=str, required=True, help="Case identifier")
    parser.add_argument("--output", type=str, default="metrics.json", help="Output metrics file")
    args = parser.parse_args()

    try:
        if args.Cw is None:
            cw = wave_resistance_coefficient(
                L=args.L, B=args.B, T=args.T, Cb=args.Cb, V=args.V,
                S=args.S, rho=args.rho,
            )
            cw_source = "computed (Michell thin-ship)"
        else:
            cw = args.Cw
            cw_source = "command-line override (--Cw)"
        result = compute_resistance(
            L=args.L, B=args.B, T=args.T, Cb=args.Cb, S=args.S,
            V=args.V, nu=args.nu, form_factor=args.form_factor,
            Cw=cw, Ca=args.Ca, rho=args.rho
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Write metrics file - ONLY numeric values (TensorBench requirement)
    metrics = {
        "Ct": result["Ct"],
        "Cf": result["Cf"],
        "Cw": result["Cw"],
        "Ca": result["Ca"],
        "Cfv": result["Cfv"],
        "Re": result["Re"],
        "Fn": result["Fn"],
        "Rt_N": result["Rt_N"],
    }

    output_path = Path(args.output)
    output_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"Metrics written to {output_path}")
    print(f"Case: {args.case_id}")
    print(f"  Ct = {result['Ct']:.6e}")
    print(f"  Cf = {result['Cf']:.6e}")
    print(f"  Cw = {result['Cw']:.6e}  [{cw_source}]")
    print(f"  Re = {result['Re']:.2e}")
    print(f"  Fn = {result['Fn']:.4f}")


if __name__ == "__main__":
    main()
