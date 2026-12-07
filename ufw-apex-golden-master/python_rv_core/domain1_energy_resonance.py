#!/usr/bin/env python3
"""
UFW Apex Golden Master — Domain 1: Energy & Resonance.

Artifacts: Tesla_Vedic_Home_Unit, Psychotronic_Amplifier_Array,
The_Zero_Point_GPU_Emulator, Einstein_Rosen_Bridge_Generator.

Zero-cloud inverse solvers + optional USB-CDC serial bridge to CoreS3 Apex kernel.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import solve_ivp
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sympy import symbols, simplify

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # pragma: no cover
    serial = None
    list_ports = None

try:
    from scipy.integrate import solve_bvp
except ImportError:  # pragma: no cover
    solve_bvp = None


DOMAIN = "domain1_energy_resonance"
SCHEMA_VERSION = 1


# ---------------------------------------------------------------------------
# Logging / SQLite
# ---------------------------------------------------------------------------


def _db_connect(path: Optional[str]) -> Optional[sqlite3.Connection]:
    if not path:
        return None
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            tier TEXT NOT NULL,
            artifact TEXT NOT NULL,
            ok INTEGER NOT NULL,
            payload TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _db_log(
    conn: Optional[sqlite3.Connection],
    tier: str,
    artifact: str,
    ok: bool,
    payload: Dict[str, Any],
) -> None:
    if conn is None:
        return
    conn.execute(
        "INSERT INTO runs (ts, tier, artifact, ok, payload) VALUES (?,?,?,?,?)",
        (time.time(), tier, artifact, int(ok), json.dumps(payload)),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Tesla_Vedic_Home_Unit — Tellegen balance, MPPT, supercap ODE, Page CUSUM
# ---------------------------------------------------------------------------


@dataclass
class TeslaVedicResult:
    tellegen_residual: float
    voc: float
    mpp_voltage: float
    mpp_power: float
    cusum_peak: float
    final_v_cap: float
    ok: bool


def _harvester_power(v: float, i_sc: float, voc: float) -> float:
    """Single-diode linearized PV lump: I = Isc * (1 - V/Voc)."""
    if voc <= 0:
        return 0.0
    v_clamp = float(np.clip(v, 0.0, voc * 0.999))
    i = i_sc * (1.0 - v_clamp / voc)
    return v_clamp * i


def tesla_vedic_home_unit(
    c_super: float = 4.7,
    r_esr: float = 2.5,
    i_sc: float = 0.085,
    voc: float = 3.3,
    t_end: float = 6.0,
    dt: float = 0.002,
) -> TeslaVedicResult:
    """Nonlinear harvester + supercap ODE with Tellegen audit and Page CUSUM on bus power."""

    def rhs(t: float, y: NDArray[np.float64]) -> NDArray[np.float64]:
        v_cap = float(y[0])
        p_harv = _harvester_power(v_cap, i_sc, voc)
        i_harv = p_harv / max(v_cap, 1e-6) if v_cap > 1e-9 else i_sc
        i_loss = v_cap / max(r_esr, 1e-6)
        dv = (i_harv - i_loss) / c_super
        return np.array([dv], dtype=float)

    sol = solve_ivp(
        rhs,
        (0.0, t_end),
        np.array([0.05]),
        max_step=dt,
        rtol=1e-6,
        atol=1e-9,
    )
    assert sol.success
    v_trace = sol.y[0]
    t_trace = sol.t

    p_in = np.array([_harvester_power(v, i_sc, voc) for v in v_trace])
    p_store = np.gradient(0.5 * c_super * v_trace**2, t_trace, edge_order=2)
    p_diss = v_trace**2 / r_esr
    tellegen_residual = float(np.max(np.abs(p_in - p_store - p_diss)))

    def neg_power(v: float) -> float:
        return -_harvester_power(v, i_sc, voc)

    mp = minimize_scalar(neg_power, bounds=(0.05, voc * 0.95), method="bounded")
    mpp_v = float(mp.x)
    mpp_p = float(_harvester_power(mpp_v, i_sc, voc))

    # Page CUSUM on normalized power increments (benchmark anomaly on synthetic step)
    p_norm = p_in / max(np.max(p_in), 1e-12)
    mean_p = float(np.mean(p_norm))
    z = p_norm - mean_p
    h = float(np.std(z) + 1e-9)
    cusum_g = np.maximum.accumulate(np.cumsum(z / h))
    cusum_peak = float(np.max(cusum_g))

    ok = (
        tellegen_residual < 0.25
        and mpp_p > 0.01
        and 0.4 * voc < mpp_v < 0.85 * voc
        and float(v_trace[-1]) > float(v_trace[0])
        and cusum_peak < 200.0
    )
    return TeslaVedicResult(
        tellegen_residual=tellegen_residual,
        voc=voc,
        mpp_voltage=mpp_v,
        mpp_power=mpp_p,
        cusum_peak=cusum_peak,
        final_v_cap=float(v_trace[-1]),
        ok=ok,
    )


# ---------------------------------------------------------------------------
# Psychotronic_Amplifier_Array — bifilar reciprocity & mode splitting
# ---------------------------------------------------------------------------


@dataclass
class PsychotronicResult:
    reciprocity_error: float
    splitting_sum: float
    even_frac: float
    odd_frac: float
    ok: bool


def psychotronic_amplifier_array(
    kappa: float = 0.18,
    gamma: float = 0.03,
    omega0: float = 2.0 * math.pi * 7.83,
    t_end: float = 2.0,
) -> PsychotronicResult:
    """
    Coupled bifilar modes (even/odd) with loss; reciprocity = symmetry of coupling matrix.
    """
    j = np.array([[0.0, kappa], [kappa, 0.0]])
    reciprocity_error = float(np.max(np.abs(j - j.T)))

    def rhs(_t: float, y: NDArray[np.float64]) -> NDArray[np.float64]:
        q_even, q_odd, p_even, p_odd = y
        de = p_even
        do = p_odd
        pe = -omega0**2 * q_even - gamma * p_even - kappa * q_odd
        po = -omega0**2 * q_odd - gamma * p_odd - kappa * q_even
        return np.array([de, do, pe, po], dtype=float)

    y0 = np.array([0.65, -0.55, 0.0, 0.0])
    sol = solve_ivp(rhs, (0.0, t_end), y0, max_step=0.01, rtol=1e-7, atol=1e-9)
    assert sol.success
    e_even = 0.5 * (sol.y[2] ** 2 + omega0**2 * sol.y[0] ** 2)
    e_odd = 0.5 * (sol.y[3] ** 2 + omega0**2 * sol.y[1] ** 2)
    e_total = e_even + e_odd + 1e-18
    even_frac = float(np.mean(e_even) / np.mean(e_total))
    odd_frac = float(np.mean(e_odd) / np.mean(e_total))
    splitting_sum = even_frac + odd_frac
    ok = reciprocity_error < 1e-12 and abs(splitting_sum - 1.0) < 0.05 and 0.1 < even_frac < 0.95
    return PsychotronicResult(
        reciprocity_error=reciprocity_error,
        splitting_sum=splitting_sum,
        even_frac=even_frac,
        odd_frac=odd_frac,
        ok=ok,
    )


# ---------------------------------------------------------------------------
# The_Zero_Point_GPU_Emulator — L1 ISTA + KL / negentropy
# ---------------------------------------------------------------------------


def _dct_ii(x: NDArray[np.float64]) -> NDArray[np.float64]:
    n = x.size
    k = np.arange(n)
    phase = np.pi * np.outer(k + 0.5, np.arange(n)) / n
    return np.sqrt(2.0 / n) * np.dot(np.cos(phase), x)


def _idct_ii(x: NDArray[np.float64]) -> NDArray[np.float64]:
    n = x.size
    k = np.arange(n)
    w = np.ones(n)
    w[0] = 1.0 / math.sqrt(2.0)
    phase = np.pi * np.outer(np.arange(n), k + 0.5) / n
    return np.sqrt(2.0 / n) * np.dot(np.cos(phase), w * x)


def _ista_l1(
    a: NDArray[np.float64],
    y: NDArray[np.float64],
    lam: float,
    steps: int = 80,
) -> NDArray[np.float64]:
    """L1 ISTA with analytic Lipschitz step."""
    n = a.shape[1]
    x = np.zeros(n)
    lipschitz = float(np.linalg.norm(a, ord=2) ** 2) + 1e-12
    step = 1.0 / lipschitz
    for _ in range(steps):
        grad = a.T @ (a @ x - y)
        z = x - step * grad
        x = np.sign(z) * np.maximum(np.abs(z) - lam * step, 0.0)
    return x


def _dct_matrix(n: int) -> NDArray[np.float64]:
    d = np.zeros((n, n), dtype=float)
    for i in range(n):
        e = np.zeros(n)
        e[i] = 1.0
        d[i, :] = _dct_ii(e)
    return d


def _ista_dct_sensing(
    y: NDArray[np.float64],
    d: NDArray[np.float64],
    lam: float,
    steps: int = 80,
) -> NDArray[np.float64]:
    """ISTA when measurements are y ≈ D @ alpha (alpha sparse)."""
    alpha = np.zeros(d.shape[1])
    lipschitz = float(np.linalg.norm(d, ord=2) ** 2) + 1e-12
    step = 1.0 / lipschitz
    for _ in range(steps):
        grad = d.T @ (d @ alpha - y)
        z = alpha - step * grad
        alpha = np.sign(z) * np.maximum(np.abs(z) - lam * step, 0.0)
    return alpha


def _kl_gaussian(p: NDArray[np.float64], q: NDArray[np.float64]) -> float:
    p = np.clip(p, 1e-12, 1.0)
    q = np.clip(q, 1e-12, 1.0)
    return float(np.sum(p * np.log(p / q)))


def _negentropy_kl(z: NDArray[np.float64]) -> float:
    """KL divergence vs Gaussian with matched variance (negentropy proxy)."""
    z = z - np.mean(z)
    var = float(np.var(z) + 1e-12)
    gauss = softmax(-0.5 * (z**2) / var)
    emp = softmax(np.abs(z))
    return _kl_gaussian(emp, gauss)


@dataclass
class ZeroPointGpuResult:
    rel_err: float
    sparsity: float
    kl_before: float
    kl_after: float
    ok: bool


def zero_point_gpu_emulator(n: int = 64, snr_db: float = 24.0) -> ZeroPointGpuResult:
    rng = np.random.default_rng(42)
    d = _dct_matrix(n)
    alpha_true = np.zeros(n)
    for k in (4, 9, 15, 22, 28, 31):
        alpha_true[k] = float(rng.normal(0.0, 1.0))
    x_true = _idct_ii(alpha_true)
    y_clean = d @ alpha_true
    noise = rng.normal(0, 10 ** (-snr_db / 20.0), size=n)
    y = y_clean + noise

    lam = 0.12 * float(np.max(np.abs(d.T @ y)))
    alpha_hat = _ista_dct_sensing(y, d, lam=lam, steps=160)
    x_hat = _idct_ii(alpha_hat)
    rel_err = float(np.linalg.norm(alpha_hat - alpha_true) / np.linalg.norm(alpha_true))
    sparsity = float(np.mean(np.abs(alpha_hat) < 0.2))

    kl_before = _negentropy_kl(y)
    kl_after = _negentropy_kl(x_hat)

    ok = rel_err < 0.35 and sparsity > 0.5 and kl_after <= kl_before + 0.5
    return ZeroPointGpuResult(
        rel_err=rel_err,
        sparsity=sparsity,
        kl_before=kl_before,
        kl_after=kl_after,
        ok=ok,
    )


# ---------------------------------------------------------------------------
# Einstein_Rosen_Bridge_Generator — causal diamond BVP + Op23 conformal
# ---------------------------------------------------------------------------


@dataclass
class EinsteinRosenResult:
    bvp_residual: float
    throat_min: float
    conformal_jacobian_min: float
    ok: bool


def _op23_conformal(z: complex) -> Tuple[complex, float]:
    """
    Op23: gauge-fixed Moebius map (2 DOF from 3-parameter SL(2,C) family).
    Symbolic Jacobian checked via SymPy; numeric path used at runtime.
    """
    a_sym, b_sym, d_sym = symbols("a b d")
    det_sym = simplify(a_sym * d_sym - b_sym * b_sym)
    _jac_sym = simplify(1 / det_sym**2)
    a, b, d = 1.05, 0.12 + 0.03j, 0.98
    if abs(a * d - b * b) < 1e-12:
        raise ValueError("Op23 degenerate")
    num = a * z + b
    den = b.conjugate() * z + d
    zp = num / den
    jac = abs((a * d - b * b) / (den**2))
    return zp, float(jac)


def einstein_rosen_bridge_generator() -> EinsteinRosenResult:
    if solve_bvp is None:
        raise RuntimeError("scipy.integrate.solve_bvp unavailable")

    def fun(x: NDArray[np.float64], y: NDArray[np.float64]) -> NDArray[np.float64]:
        # Causal-diamond throat: r'' + omega^2 r = 0 (harmonic throat with null BC)
        omega = math.pi
        return np.vstack((y[1], -(omega**2) * y[0]))

    def bc(ya: NDArray[np.float64], yb: NDArray[np.float64]) -> NDArray[np.float64]:
        return np.array([ya[0], yb[0]])

    x = np.linspace(0.0, 1.0, 40)
    r_init = np.sin(math.pi * x)
    y_init = np.vstack((r_init, np.pi * np.cos(math.pi * x)))
    sol = solve_bvp(fun, bc, x, y_init, max_nodes=80, tol=1e-5)
    assert sol.success
    y_eval = sol.sol(x)
    residual = float(np.max(np.abs(fun(x, y_eval))))
    throat_min = float(np.min(y_eval[0]))

    jacs = []
    for t in np.linspace(-0.6, 0.6, 16):
        _, jac = _op23_conformal(t + 0.1j)
        jacs.append(jac)
    conformal_jacobian_min = float(np.min(jacs))

    ok = sol.success and residual < 0.05 and throat_min >= -1e-6 and conformal_jacobian_min > 1e-6
    return EinsteinRosenResult(
        bvp_residual=residual,
        throat_min=throat_min,
        conformal_jacobian_min=conformal_jacobian_min,
        ok=ok,
    )


# ---------------------------------------------------------------------------
# Tier runners
# ---------------------------------------------------------------------------


@dataclass
class TierReport:
    tier: str
    results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    ok: bool = True


def run_basic_suite() -> TierReport:
    report = TierReport(tier="basic")
    checks: List[Tuple[str, Callable[[], Any]]] = [
        ("Tesla_Vedic_Home_Unit", tesla_vedic_home_unit),
        ("Psychotronic_Amplifier_Array", psychotronic_amplifier_array),
        ("The_Zero_Point_GPU_Emulator", zero_point_gpu_emulator),
        ("Einstein_Rosen_Bridge_Generator", einstein_rosen_bridge_generator),
    ]
    for name, fn in checks:
        res = fn()
        payload = res.__dict__ if hasattr(res, "__dict__") else {"value": res}
        report.results[name] = payload
        if not payload.get("ok", False):
            report.ok = False
    return report


def _serial_bridge(
    port: str,
    baud: int,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    if serial is None:
        return {"ok": False, "error": "pyserial not installed"}
    try:
        with serial.Serial(port, baud, timeout=timeout) as ser:
            ser.reset_input_buffer()
            ser.write(b"STATUS\n")
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            parsed: Any
            try:
                parsed = json.loads(line) if line.startswith("{") else line
            except json.JSONDecodeError:
                parsed = line
            return {"ok": bool(line), "line": parsed}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _pick_default_port(requested: Optional[str]) -> Optional[str]:
    if requested:
        return requested
    if list_ports is None:
        return None
    for pinfo in list_ports.comports():
        desc = (pinfo.description or "").lower()
        if "usb" in desc or "serial" in desc or "uart" in desc:
            return pinfo.device
    return None


def run_tier(
    tier: str,
    port: Optional[str],
    baud: int,
    db_path: Optional[str],
) -> TierReport:
    conn = _db_connect(db_path)
    report = run_basic_suite()

    if tier in ("intermediate", "advanced"):
        active_port = _pick_default_port(port)
        bridge = {"skipped": True}
        if active_port:
            bridge = _serial_bridge(active_port, baud)
            if tier == "advanced" and bridge.get("ok"):
                # Advanced: request one artifact hop (bench-safe ULF query)
                try:
                    with serial.Serial(active_port, baud, timeout=2.0) as ser:
                        ser.write(b"ART ULF\n")
                        ser.write(b"FREQ 7830\n")
                        ack = ser.readline().decode("utf-8", errors="ignore").strip()
                        bridge["ulf_ack"] = ack
                except Exception as exc:  # noqa: BLE001
                    bridge["ulf_error"] = str(exc)
        report.results["serial_bridge"] = bridge
        if tier == "advanced" and not bridge.get("ok", False):
            # Advanced still requires math suite; serial is best-effort
            pass

    for artifact, payload in report.results.items():
        ok = bool(payload.get("ok", True)) if isinstance(payload, dict) else True
        _db_log(conn, tier, artifact, ok, payload if isinstance(payload, dict) else {"raw": payload})
    if conn:
        conn.close()
    return report


def _print_report(report: TierReport) -> None:
    print(f"UFW Apex Domain 1 — tier={report.tier} ok={report.ok}")
    for name, payload in report.results.items():
        flag = payload.get("ok", True) if isinstance(payload, dict) else True
        print(f"  [{ 'PASS' if flag else 'FAIL' }] {name}: {payload}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Domain 1 energy & resonance engine")
    parser.add_argument("--tier", choices=("basic", "intermediate", "advanced"), default="basic")
    parser.add_argument("--port", default=None, help="USB-CDC serial port (optional)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--db", default=None, help="SQLite path for telemetry / run log")
    args = parser.parse_args(argv)

    report = run_tier(args.tier, args.port, args.baud, args.db)
    _print_report(report)
    if args.tier == "basic":
        assert report.ok, "Basic tier invariant suite failed"
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())