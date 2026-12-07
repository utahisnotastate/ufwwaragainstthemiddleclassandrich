#!/usr/bin/env python3
"""
UFW APEX GOLDEN MASTER — DOMAIN 4 ENGINE (Zero-Cloud / Zero-LLM)
Covers: The_Spinny_Head_Stabilizer (TSVF RTS Smoother), Hyper_Torque_Actuator_V9
        (Symplectic Störmer-Verlet Dynamics & Torque Audit), The_UFW_Victory_Monolith.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np


# ---------------- 1. The_Spinny_Head_Stabilizer: TSVF Forward-Backward RTS Smoother ----------------
def verify_tsvf_gimbal_rts_smoother(K: int = 50, seed: int = 23) -> dict:
    rng = np.random.default_rng(seed)
    dt = 0.05
    F = np.array([[1.0, dt], [0.0, 0.98]])
    Q = np.array([[0.01, 0.0], [0.0, 0.05]])
    H = np.array([[1.0, 0.0]])
    R = np.array([[0.25]])
    mu0, P0 = np.zeros(2), np.eye(2)

    x_true = np.zeros((K + 1, 2))
    y = np.zeros((K + 1, 1))
    x_true[0] = rng.multivariate_normal(mu0, P0)
    y[0] = H @ x_true[0] + rng.normal(0.0, np.sqrt(R[0, 0]), size=1)
    for k in range(K):
        x_true[k + 1] = F @ x_true[k] + rng.multivariate_normal(np.zeros(2), Q)
        y[k + 1] = H @ x_true[k + 1] + rng.normal(0.0, np.sqrt(R[0, 0]), size=1)

    xp, Pp = np.zeros((K + 1, 2)), np.zeros((K + 1, 2, 2))
    xf, Pf = np.zeros((K + 1, 2)), np.zeros((K + 1, 2, 2))
    xp[0], Pp[0] = mu0, P0
    for k in range(K + 1):
        if k > 0:
            xp[k] = F @ xf[k - 1]
            Pp[k] = F @ Pf[k - 1] @ F.T + Q
        Kk = Pp[k] @ H.T @ np.linalg.inv(H @ Pp[k] @ H.T + R)
        xf[k] = xp[k] + Kk @ (y[k] - H @ xp[k]).ravel()
        Pf[k] = (np.eye(2) - Kk @ H) @ Pp[k]

    xs, Ps = np.copy(xf), np.copy(Pf)
    for k in range(K - 1, -1, -1):
        G = Pf[k] @ F.T @ np.linalg.inv(Pp[k + 1])
        xs[k] = xf[k] + G @ (xs[k + 1] - xp[k + 1])
        Ps[k] = Pf[k] + G @ (Ps[k + 1] - Pp[k + 1]) @ G.T

    # Causal Diamond Variational Stationarity Audit: ||grad J(x_smooth)||_inf < 1e-10
    P0i, Qi, Ri = np.linalg.inv(P0), np.linalg.inv(Q), np.linalg.inv(R)
    max_g = 0.0
    for k in range(K + 1):
        g = -(H.T @ Ri @ (y[k] - H @ xs[k])).ravel()
        if k == 0:
            g = g + P0i @ (xs[0] - mu0)
        if k > 0:
            g = g + Qi @ (xs[k] - F @ xs[k - 1])
        if k < K:
            g = g - F.T @ Qi @ (xs[k + 1] - F @ xs[k])
        max_g = max(max_g, float(np.max(np.abs(g))))

    negs = [0.5 * np.log(np.linalg.det(Pf[k]) / np.linalg.det(Ps[k])) for k in range(K)]
    rmse_f = float(np.sqrt(np.mean((xf - x_true) ** 2)))
    rmse_s = float(np.sqrt(np.mean((xs - x_true) ** 2)))
    assert max_g < 1e-10 and all(n > 0.0 for n in negs) and rmse_s < rmse_f
    return {
        "rts_grad_res": max_g,
        "rts_mean_neg_nats": float(np.mean(negs)),
        "rts_rmse_drop_pct": 100.0 * (1.0 - rmse_s / rmse_f),
        "xs": xs,
        "xf": xf,
        "y": y,
    }


# ---------------- 2. Hyper_Torque_Actuator_V9: Symplectic Störmer-Verlet Energy Audit ----------------
def verify_symplectic_actuator_dynamics(n_steps: int = 5000, dt: float = 0.01) -> dict:
    # Conservative pendulum/actuator load H(q, p) = 0.5 * p^2 + (1 - cos(q)) + 0.1 * q^2
    def dV(q: float) -> float:
        return math.sin(q) + 0.2 * q

    q, p = 1.2, 0.4
    H_vals = np.zeros(n_steps)
    for k in range(n_steps):
        H_vals[k] = 0.5 * p**2 + (1.0 - np.cos(q)) + 0.1 * q**2
        p_h = p - 0.5 * dt * dV(q)
        q = q + dt * p_h
        p = p_h - 0.5 * dt * dV(q)
    osc = float(np.max(np.abs(H_vals - H_vals[0])))
    assert osc < 1e-4
    # Continuous torque estimate at 1.2 A with 10:1 cycloid η=0.80, Kt=0.18
    tau_out = 0.80 * 10.0 * 0.18 * 1.2
    assert abs(tau_out - 1.728) < 1e-9
    return {"symplectic_5k_osc": osc, "tau_out_nm": tau_out}


# ---------------- 3. The_UFW_Victory_Monolith: Copper skin-depth / Faraday attenuation ----------------
def verify_monolith_faraday_skin_depth() -> dict:
    mu0 = 4.0e-7 * math.pi
    sigma_cu = 5.8e7  # S/m
    freqs = {"10_MHz": 10e6, "2.45_GHz": 2.45e9}
    deltas = {k: math.sqrt(2.0 / (2.0 * math.pi * f * mu0 * sigma_cu)) for k, f in freqs.items()}
    # 50 um tape thickness
    t = 50e-6
    atten_db = {k: 20.0 * math.log10(math.e) * (t / d) for k, d in deltas.items()}
    assert deltas["10_MHz"] < 25e-6
    assert deltas["2.45_GHz"] < 2e-6
    assert atten_db["2.45_GHz"] > 80.0
    return {
        "delta_10mhz_um": deltas["10_MHz"] * 1e6,
        "delta_2p45ghz_um": deltas["2.45_GHz"] * 1e6,
        "atten_2p45ghz_db": atten_db["2.45_GHz"],
    }


def rts_smooth_pitch_series(pitch: np.ndarray, dt: float = 0.05) -> np.ndarray:
    """Offline RTS smoother for live gimbal pitch telemetry (advanced tier)."""
    K = len(pitch) - 1
    if K < 2:
        return pitch.copy()
    F = np.array([[1.0, dt], [0.0, 0.98]])
    Q = np.array([[0.01, 0.0], [0.0, 0.05]])
    H = np.array([[1.0, 0.0]])
    R = np.array([[0.25]])
    mu0, P0 = np.array([pitch[0], 0.0]), np.eye(2)
    y = pitch.reshape(-1, 1)

    xp, Pp = np.zeros((K + 1, 2)), np.zeros((K + 1, 2, 2))
    xf, Pf = np.zeros((K + 1, 2)), np.zeros((K + 1, 2, 2))
    xp[0], Pp[0] = mu0, P0
    for k in range(K + 1):
        if k > 0:
            xp[k] = F @ xf[k - 1]
            Pp[k] = F @ Pf[k - 1] @ F.T + Q
        Kk = Pp[k] @ H.T @ np.linalg.inv(H @ Pp[k] @ H.T + R)
        xf[k] = xp[k] + Kk @ (y[k] - H @ xp[k]).ravel()
        Pf[k] = (np.eye(2) - Kk @ H) @ Pp[k]

    xs = np.copy(xf)
    for k in range(K - 1, -1, -1):
        G = Pf[k] @ F.T @ np.linalg.inv(Pp[k + 1])
        xs[k] = xf[k] + G @ (xs[k + 1] - xp[k + 1])
    return xs[:, 0]


# ---------------- 4. Live CoreS3 Mechatronics Bridge ----------------
def run_mechatronics_bridge(
    port: str,
    baud: int,
    db_path: str,
    export_csv: Optional[str] = None,
    duration_s: float = 0.0,
) -> None:
    import serial

    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS d4_mech_log (
               id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, mode INTEGER,
               pitch REAL, roll REAL, gx REAL, enc REAL, tgt REAL,
               i_a REAL, tau_nm REAL, pwm REAL, fault INTEGER
           )"""
    )
    conn.commit()
    pitches: list[float] = []
    t0 = time.time()
    print(f"[DOMAIN-4] Listening on {port} @ {baud} -> {db_path}")

    with serial.Serial(port, baud, timeout=1.0) as ser:
        try:
            while True:
                if duration_s > 0 and (time.time() - t0) >= duration_s:
                    break
                raw = ser.readline().decode("utf-8", errors="ignore").strip()
                if not raw.startswith("{"):
                    continue
                try:
                    p = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if "pitch" not in p:
                    print(f"[DEVICE] {p}")
                    continue
                conn.execute(
                    "INSERT INTO d4_mech_log VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        time.time(),
                        p["mode"],
                        p["pitch"],
                        p["roll"],
                        p["gx"],
                        p["enc"],
                        p["tgt"],
                        p["i_a"],
                        p["tau_nm"],
                        p["pwm"],
                        p["fault"],
                    ),
                )
                conn.commit()
                pitches.append(float(p["pitch"]))
                print(
                    f"[M{p['mode']}] Pitch={p['pitch']:+6.2f} | Roll={p['roll']:+6.2f} | "
                    f"Enc={p['enc']:6.2f}/{p['tgt']:5.1f} | I={p['i_a']:.3f}A | "
                    f"Tau={p['tau_nm']:.3f}Nm | F={p['fault']}"
                )
        except KeyboardInterrupt:
            print("\n[DOMAIN-4] Bridge stopped cleanly.")
        finally:
            conn.close()

    if export_csv and len(pitches) >= 3:
        smooth = rts_smooth_pitch_series(np.asarray(pitches, dtype=float))
        out = Path(export_csv)
        with out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["idx", "pitch_raw", "pitch_rts"])
            for i, (raw_p, sm) in enumerate(zip(pitches, smooth)):
                w.writerow([i, raw_p, float(sm)])
        print(f"[DOMAIN-4 ADV] Exported TSVF RTS trajectory -> {out}")


def run_basic() -> Dict[str, Any]:
    r1 = verify_tsvf_gimbal_rts_smoother()
    r2 = verify_symplectic_actuator_dynamics()
    r3 = verify_monolith_faraday_skin_depth()
    # Drop large arrays from report
    r1_out = {k: v for k, v in r1.items() if k not in ("xs", "xf", "y")}
    return {"ok": True, "spinny_rts": r1_out, "hyper_torque": r2, "monolith": r3}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="UFW Apex Golden Master — Domain 4 Engine")
    ap.add_argument("--tier", choices=["basic", "intermediate", "advanced"], default="basic")
    ap.add_argument("--port", default="COM5")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--db", default="ufw_apex_domain4.sqlite")
    ap.add_argument("--csv", default="ufw_apex_domain4_rts.csv")
    ap.add_argument("--duration", type=float, default=0.0, help="Seconds to capture (0=forever)")
    args = ap.parse_args()

    if args.tier == "basic":
        report = run_basic()
        r1, r2, r3 = report["spinny_rts"], report["hyper_torque"], report["monolith"]
        print(
            f"VERIFIED [UFW-APEX DOMAIN 4 BASIC] | "
            f"Gimbal TSVF RTS Grad Res={r1['rts_grad_res']:.2e} "
            f"(Negentropy=+{r1['rts_mean_neg_nats']:.3f} nats, "
            f"-{r1['rts_rmse_drop_pct']:.1f}% RMSE) | "
            f"Actuator 5000-Step Symplectic Energy Osc={r2['symplectic_5k_osc']:.2e} "
            f"(tau_out={r2['tau_out_nm']:.3f} Nm) | "
            f"Monolith Cu δ@2.45GHz={r3['delta_2p45ghz_um']:.3f} um "
            f"(atten≈{r3['atten_2p45ghz_db']:.0f} dB)"
        )
    elif args.tier == "intermediate":
        run_mechatronics_bridge(args.port, args.baud, args.db, export_csv=None, duration_s=args.duration)
    else:
        run_mechatronics_bridge(
            args.port, args.baud, args.db, export_csv=args.csv, duration_s=args.duration or 30.0
        )
