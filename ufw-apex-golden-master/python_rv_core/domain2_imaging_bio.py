#!/usr/bin/env python3
"""
UFW Apex Golden Master — Domain 2: Imaging & Diffusion (B2).

Artifacts:
  - Holographic_Printing_Press_V5 — Calderón sealed K4 EIT, Gauss–Newton
  - The_Bio_Alchemist_Printer — NIR diffuse optical tomography (Rytov linearization)
  - Molecular_Cornucopia_Unit — simplex-constrained spectral unmixing (MVES)
  - Cellular_Regenesis_Chamber — Morozov–Tikhonov backward diffusion (phantom-only sim)

Tiers:
  basic        — deterministic NumPy/SciPy solvers (assert-pass self-test)
  intermediate — USB-CDC serial bridge + SQLite logger
  advanced     — serial bridge + optional live EIT Gauss–Newton on streamed frames

BENCH / PHANTOM ONLY — not for human tissue without IEC 60601-1 isolation.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from scipy import linalg, optimize
from scipy.sparse import diags

try:
    import serial
    import serial.tools.list_ports
except ImportError:  # pragma: no cover
    serial = None

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = REPO_ROOT / "data" / "domain2_telemetry.sqlite"

M5STACK_VID_PID = (
    (0x1A86, 0x55D4),
    (0x1A86, 0x7523),
    (0x0403, 0x6001),
    (0x10C4, 0xEA60),
    (0x303A, 0x1001),
)


def _log(msg: str) -> None:
    print(f"[domain2] {msg}", flush=True)


# ---------------------------------------------------------------------------
# HPP V5 — Calderón sealed K₄ EIT (4 electrodes, complete graph)
# ---------------------------------------------------------------------------


def _k4_electrode_angles() -> np.ndarray:
    """Four electrodes equally spaced on a unit disk boundary."""
    return np.linspace(0.0, 2.0 * math.pi, 4, endpoint=False)


def _k4_pair_list() -> tuple[tuple[int, int], ...]:
    return ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))


def _k4_voltages_from_diffs(diffs: np.ndarray) -> np.ndarray:
    """Least-squares potentials v (v[0]=0 gauge) for K4 pairwise differential targets."""
    pairs = _k4_pair_list()
    b = np.zeros((6, 4))
    for m, (i, j) in enumerate(pairs):
        b[m, i] = 1.0
        b[m, j] = -1.0
    gauge = np.zeros((1, 4))
    gauge[0, 0] = 1.0
    system = np.vstack([b, gauge])
    rhs = np.concatenate([np.asarray(diffs, dtype=float).ravel(), [0.0]])
    v, *_ = linalg.lstsq(system, rhs)
    return v


def _calderon_prefilter(voltages: np.ndarray) -> np.ndarray:
    """
    Sealed-core high-pass on pairwise differentials (Calderón-style DN conditioning).
    Input: raw 4-electrode potentials. Output: 6 pairwise differential measurements.
    """
    v = np.asarray(voltages, dtype=float).ravel()
    if v.size != 4:
        raise ValueError("K4 EIT expects 4 electrode voltages")
    pairs = _k4_pair_list()
    diffs = np.array([v[i] - v[j] for i, j in pairs])
    # Remove common-mode / mean pairwise offset (sealed reference)
    return diffs - np.mean(diffs)


def _eit_sensitivity_k4(sigma: np.ndarray, n_pixels: int = 16) -> np.ndarray:
    """
    Linearized sensitivity matrix for a circular phantom (2D EIT toy model).
    sigma: n_pixels conductivity perturbation around homogeneous background.
    Returns Jacobian J (6 x n_pixels).
    """
    angles = _k4_electrode_angles()
    centers = np.linspace(0.35, 0.85, int(np.sqrt(n_pixels)))
    grid_x, grid_y = np.meshgrid(centers, centers)
    pixels = np.column_stack([grid_x.ravel(), grid_y.ravel()])[:n_pixels]
    pairs = _k4_pair_list()
    j = np.zeros((6, n_pixels))
    for m, (ei, ej) in enumerate(pairs):
        ri = np.array([math.cos(angles[ei]), math.sin(angles[ei])])
        rj = np.array([math.cos(angles[ej]), math.sin(angles[ej])])
        for p, (px, py) in enumerate(pixels):
            d_i = np.linalg.norm(np.array([px, py]) - ri) + 1e-3
            d_j = np.linalg.norm(np.array([px, py]) - rj) + 1e-3
            j[m, p] = (1.0 / d_i - 1.0 / d_j) * (px**2 + py**2)
    return j


def hpp_v5_gauss_newton(
    measurements: np.ndarray,
    n_pixels: int = 16,
    max_iter: int = 25,
    lam: float = 1e-2,
) -> tuple[np.ndarray, float]:
    """
    Calderón-conditioned Gauss–Newton recovery of conductivity map on K₄ bench phantom.
    """
    y = _calderon_prefilter(measurements)
    sigma = np.ones(n_pixels)
    for _ in range(max_iter):
        j = _eit_sensitivity_k4(sigma, n_pixels=n_pixels)
        pred = j @ (sigma - 1.0)
        pred = pred - np.mean(pred)
        resid = y - pred
        jt_j = j.T @ j + lam * np.eye(n_pixels)
        delta = linalg.solve(jt_j, j.T @ resid, assume_a="pos")
        sigma = np.clip(sigma + delta, 0.2, 3.0)
    pred = j @ (sigma - 1.0)
    pred = pred - np.mean(pred)
    final_resid = float(np.linalg.norm(y - pred))
    return sigma, final_resid


def hpp_v5_basic_selftest() -> None:
    n = 16
    sigma_true = np.ones(n)
    sigma_true[5:8] = 1.45
    j = _eit_sensitivity_k4(sigma_true, n_pixels=n)
    target_diffs = j @ (sigma_true - 1.0)
    v_syn = _k4_voltages_from_diffs(target_diffs)
    sigma_hat, resid = hpp_v5_gauss_newton(v_syn, n_pixels=n)
    bump = float(np.mean(sigma_hat[5:8]))
    assert resid < 0.35, f"HPP residual too large: {resid}"
    assert bump > 1.05, f"HPP bump not recovered: {bump}"
    _log(f"HPP V5 K4 EIT PASS — residual={resid:.4f}, bump={bump:.3f}")


# ---------------------------------------------------------------------------
# Bio Alchemist — Rytov DOT Gauss–Newton
# ---------------------------------------------------------------------------


def _dot_layout(grid_n: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    sources = [(1, grid_n // 2), (grid_n - 2, grid_n // 2)]
    detectors = [(grid_n // 2, 1), (grid_n // 2, grid_n - 2)]
    return sources, detectors


def _dot_rytov_sensitivity(grid_n: int) -> np.ndarray:
    """
    Linearized Rytov log-flux sensitivity (diffusive path kernels).
    Each row: sensitivity of log-intensity to absorption at each pixel.
    """
    sources, detectors = _dot_layout(grid_n)
    xs = np.linspace(0.0, 1.0, grid_n)
    ys = np.linspace(0.0, 1.0, grid_n)
    n_pix = grid_n * grid_n
    rows: list[np.ndarray] = []
    for s in sources:
        sx, sy = xs[s[0]], ys[s[1]]
        for d in detectors:
            dx, dy = xs[d[0]], ys[d[1]]
            row = np.zeros(n_pix)
            for p in range(n_pix):
                px, py = p % grid_n, p // grid_n
                cx, cy = xs[px], ys[py]
                # Distance of pixel center to source–detector chord (DOT path kernel)
                num = abs((dy - sy) * cx - (dx - sx) * cy + dx * sy - dy * sx)
                den = math.hypot(dx - sx, dy - sy) + 1e-6
                dist = num / den
                along = (cx - sx) * (dx - sx) + (cy - sy) * (dy - sy)
                if 0.0 <= along <= (dx - sx) ** 2 + (dy - sy) ** 2:
                    row[p] = math.exp(-(dist**2) / 0.02)
            if np.max(row) > 0:
                row /= np.max(row)
            rows.append(row)
    return np.vstack(rows)


def _dot_forward_rytov_linear(mu_a: np.ndarray, a_mat: np.ndarray, baseline: np.ndarray) -> np.ndarray:
    """Rytov linearization: log I ≈ baseline − A @ μ_a."""
    return baseline - a_mat @ mu_a


def bio_alchemist_rytov_gn(
    measurements: np.ndarray,
    grid_n: int = 6,
    max_iter: int = 20,
    lam: float = 0.05,
) -> tuple[np.ndarray, float]:
    a_mat = _dot_rytov_sensitivity(grid_n)
    baseline = np.zeros(a_mat.shape[0])
    y = np.asarray(measurements, dtype=float).ravel()
    rhs = baseline - y  # equals A @ mu_a in the linear Rytov regime
    mu = np.full(grid_n * grid_n, 0.12)
    for _ in range(max_iter):
        jt_j = a_mat.T @ a_mat + lam * np.eye(mu.size)
        mu = linalg.solve(jt_j, a_mat.T @ rhs, assume_a="pos")
        mu = np.clip(mu, 0.02, 0.6)
    y_pred = _dot_forward_rytov_linear(mu, a_mat, baseline)
    return mu, float(np.linalg.norm(y - y_pred))


def bio_alchemist_basic_selftest() -> None:
    grid_n = 6
    mu_true = np.full(grid_n * grid_n, 0.12)
    c = grid_n // 2
    for row in range(c - 1, c + 2):
        for col in range(c - 1, c + 2):
            mu_true[row * grid_n + col] = 0.28
    a_mat = _dot_rytov_sensitivity(grid_n)
    meas = _dot_forward_rytov_linear(mu_true, a_mat, np.zeros(a_mat.shape[0]))
    mu_hat, resid = bio_alchemist_rytov_gn(meas, grid_n=grid_n, max_iter=25, lam=0.03)
    bump_idx = [row * grid_n + col for row in range(c - 1, c + 2) for col in range(c - 1, c + 2)]
    bump_mean = float(np.mean(mu_hat[bump_idx]))
    bg_mean = float((np.sum(mu_hat) - np.sum(mu_hat[bump_idx])) / (mu_hat.size - len(bump_idx)))
    assert resid < 0.12, f"DOT residual {resid}"
    assert bump_mean > bg_mean * 1.08, "DOT absorption bump not found"
    _log(f"Bio Alchemist Rytov DOT PASS — residual={resid:.4f}, bump/bg={bump_mean/bg_mean:.3f}")


# ---------------------------------------------------------------------------
# Molecular Cornucopia — simplex spectral unmixing
# ---------------------------------------------------------------------------


def cornucopia_simplex_unmix(
    spectrum: np.ndarray,
    endmembers: np.ndarray,
) -> np.ndarray:
    """
    Craig MVES-style non-negative unmixing with sum-to-one simplex constraint.
    endmembers: (n_bands, n_pigments)
    """
    spec = np.asarray(spectrum, dtype=float).ravel()
    e = np.asarray(endmembers, dtype=float)
    n_pigments = e.shape[1]

    def objective(a: np.ndarray) -> float:
        return float(np.sum((spec - e @ a) ** 2))

    cons = {"type": "eq", "fun": lambda a: np.sum(a) - 1.0}
    bounds = [(0.0, 1.0)] * n_pigments
    x0 = np.full(n_pigments, 1.0 / n_pigments)
    result = optimize.minimize(objective, x0, method="SLSQP", bounds=bounds, constraints=cons)
    if not result.success:
        raise RuntimeError(f"simplex unmix failed: {result.message}")
    return result.x


def cornucopia_basic_selftest() -> None:
    # AS7341-like 10 band toy endmembers
    bands = np.linspace(415, 855, 10)
    e_red = np.exp(-((bands - 680) ** 2) / (2 * 35**2))
    e_green = np.exp(-((bands - 550) ** 2) / (2 * 40**2))
    e_blue = np.exp(-((bands - 450) ** 2) / (2 * 30**2))
    e = np.column_stack([e_red, e_green, e_blue])
    a_true = np.array([0.55, 0.30, 0.15])
    spec = e @ a_true + np.random.default_rng(0).normal(0, 0.002, bands.size)
    a_hat = cornucopia_simplex_unmix(spec, e)
    err = float(np.linalg.norm(a_hat - a_true))
    assert abs(np.sum(a_hat) - 1.0) < 1e-6
    assert err < 0.08, f"unmix error {err}"
    _log(f"Cornucopia MVES PASS — coeff err={err:.4f}")


# ---------------------------------------------------------------------------
# Cellular Regenesis — Morozov–Tikhonov backward diffusion (1D phantom roll-back)
# ---------------------------------------------------------------------------


def _heat_forward_matrix(n: int, dt: float, dx: float, kappa: float) -> np.ndarray:
    """Explicit stable-ish forward diffusion operator (single step matrix)."""
    r = kappa * dt / (dx * dx)
    main = np.full(n, 1.0 - 2.0 * r)
    off = np.full(n - 1, r)
    a = diags([off, main, off], [-1, 0, 1]).toarray()
    return a


def regenesis_backward_morozov(
    u_final: np.ndarray,
    n_steps: int,
    dt: float,
    dx: float,
    kappa: float,
    noise_level: float,
) -> tuple[np.ndarray, float]:
    """
    Morozov discrepancy principle for Tikhonov-regularized backward heat solve.
    Phantom rollback only — not a clinical device.
    """
    uT = np.asarray(u_final, dtype=float).ravel()
    n = uT.size
    f = _heat_forward_matrix(n, dt, dx, kappa)
    # Build forward stack F^n
    fn = np.linalg.matrix_power(f, n_steps)

    def tikhonov_solve(alpha: float) -> np.ndarray:
        ata = fn.T @ fn + alpha * np.eye(n)
        atb = fn.T @ uT
        return linalg.solve(ata, atb, assume_a="pos")

    target = noise_level * math.sqrt(n)
    alphas = np.logspace(-6, 0, 40)
    best_u0 = tikhonov_solve(alphas[0])
    best_gap = float("inf")
    chosen_alpha = alphas[0]
    for alpha in alphas:
        u0 = tikhonov_solve(alpha)
        forward = fn @ u0
        gap = abs(np.linalg.norm(forward - uT) - target)
        if gap < best_gap:
            best_gap = gap
            best_u0 = u0
            chosen_alpha = alpha
    resid = float(np.linalg.norm(fn @ best_u0 - uT))
    _log(f"Regenesis Morozov alpha={chosen_alpha:.2e}, ||Fu0-uT||={resid:.4f}")
    return best_u0, chosen_alpha


def regenesis_basic_selftest() -> None:
    rng = np.random.default_rng(1)
    n = 32
    dx = 1.0 / (n + 1)
    dt = 0.45 * dx * dx
    kappa = 0.08
    x = np.linspace(0.0, 1.0, n)
    u0_true = np.exp(-((x - 0.35) ** 2) / 0.01)
    f = _heat_forward_matrix(n, dt, dx, kappa)
    uT = np.linalg.matrix_power(f, 12) @ u0_true
    uT_noisy = uT + rng.normal(0, 0.002, n)
    u0_hat, _ = regenesis_backward_morozov(uT_noisy, 12, dt, dx, kappa, noise_level=0.002)
    corr = float(np.corrcoef(u0_true, u0_hat)[0, 1])
    assert corr > 0.92, f"backward diffusion correlation {corr}"
    _log(f"Regenesis chamber PASS — corr={corr:.4f}")


# ---------------------------------------------------------------------------
# Serial bridge (Intermediate / Advanced)
# ---------------------------------------------------------------------------


@dataclass
class SerialBridgeConfig:
    port: Optional[str] = None
    baud: int = 115200
    db_path: Path = DEFAULT_DB
    dwell_s: float = 5.0
    live_eit: bool = False


def find_m5_serial_port(preferred: Optional[str] = None) -> Optional[str]:
    if preferred:
        return preferred
    if serial is None:
        return None
    for pinfo in serial.tools.list_ports.comports():
        if pinfo.vid is None or pinfo.pid is None:
            continue
        for vid, pid in M5STACK_VID_PID:
            if pinfo.vid == vid and pinfo.pid == pid:
                return pinfo.device
    return None


def init_sqlite(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            channel TEXT NOT NULL,
            payload TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def parse_domain2_line(line: str) -> Optional[tuple[str, dict]]:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = [p.strip() for p in line.split(",")]
    tag = parts[0].upper()
    if tag == "EIT" and len(parts) >= 5:
        return "EIT", {"electrodes": [float(x) for x in parts[1:5]]}
    if tag == "NIR" and len(parts) >= 3:
        return "NIR", {"I": float(parts[1]), "Q": float(parts[2])}
    if tag == "SPEC" and len(parts) >= 2:
        return "SPEC", {"bands": [float(x) for x in parts[1:]]}
    if tag == "CHAMBER" and len(parts) >= 2:
        return "CHAMBER", {"duty": float(parts[1])}
    if tag == "STAT":
        return "STAT", {"raw": parts[1:]}
    return None


def run_serial_bridge(cfg: SerialBridgeConfig) -> None:
    if serial is None:
        raise RuntimeError("pyserial required for intermediate/advanced tiers (pip install pyserial)")

    port = find_m5_serial_port(cfg.port)
    if not port:
        raise RuntimeError(
            "No M5/CoreS3 serial port detected. Pass --port COMx or connect USB-CDC bench firmware."
        )

    conn = init_sqlite(cfg.db_path)
    _log(f"Serial bridge on {port} @ {cfg.baud}, SQLite={cfg.db_path}, dwell={cfg.dwell_s}s")

    eit_buffer: list[np.ndarray] = []
    deadline = time.time() + cfg.dwell_s

    with serial.Serial(port, cfg.baud, timeout=0.25) as ser:
        while time.time() < deadline:
            raw = ser.readline()
            if not raw:
                continue
            try:
                text = raw.decode("utf-8", errors="replace")
            except Exception:
                continue
            parsed = parse_domain2_line(text)
            if not parsed:
                continue
            channel, payload = parsed
            conn.execute(
                "INSERT INTO samples (ts, channel, payload) VALUES (?,?,?)",
                (time.time(), channel, json.dumps(payload)),
            )
            conn.commit()
            if channel == "EIT" and "electrodes" in payload:
                eit_buffer.append(np.array(payload["electrodes"], dtype=float))
                if cfg.live_eit and len(eit_buffer) >= 3:
                    stack = np.mean(np.stack(eit_buffer[-3:], axis=0), axis=0)
                    sigma, resid = hpp_v5_gauss_newton(stack)
                    _log(
                        f"live EIT — mean sigma={float(np.mean(sigma)):.3f}, "
                        f"residual={resid:.4f}, bump max={float(np.max(sigma)):.3f}"
                    )
            _log(f"RX {channel}: {payload}")

    count = conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
    conn.close()
    _log(f"Bridge complete — {count} rows stored")


# ---------------------------------------------------------------------------
# Tier runners
# ---------------------------------------------------------------------------


def run_basic_tier() -> None:
    _log("=== Domain 2 BASIC tier self-test ===")
    hpp_v5_basic_selftest()
    bio_alchemist_basic_selftest()
    cornucopia_basic_selftest()
    regenesis_basic_selftest()
    _log("=== Domain 2 BASIC — ALL PASS ===")


def run_intermediate_tier(port: Optional[str], db: Path, dwell: float) -> None:
    run_basic_tier()
    cfg = SerialBridgeConfig(port=port, db_path=db, dwell_s=dwell, live_eit=False)
    try:
        run_serial_bridge(cfg)
    except RuntimeError as exc:
        _log(f"INTERMEDIATE bridge skipped (hardware): {exc}")
        _log("INTERMEDIATE tier: math PASS, bridge SOFT-SKIP without device")


def run_advanced_tier(port: Optional[str], db: Path, dwell: float) -> None:
    run_basic_tier()
    cfg = SerialBridgeConfig(port=port, db_path=db, dwell_s=dwell, live_eit=True)
    try:
        run_serial_bridge(cfg)
    except RuntimeError as exc:
        _log(f"ADVANCED bridge skipped (hardware): {exc}")
        _log("ADVANCED tier: math PASS, live EIT SOFT-SKIP without device")


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="UFW Apex Domain 2 — Imaging & Diffusion")
    p.add_argument("--tier", choices=("basic", "intermediate", "advanced"), default="basic")
    p.add_argument("--port", default=None, help="Serial port override (e.g. COM5)")
    p.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite telemetry path")
    p.add_argument("--dwell", type=float, default=5.0, help="Serial capture seconds")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.tier == "basic":
        run_basic_tier()
    elif args.tier == "intermediate":
        run_intermediate_tier(args.port, args.db, args.dwell)
    else:
        run_advanced_tier(args.port, args.db, args.dwell)
    return 0


if __name__ == "__main__":
    sys.exit(main())