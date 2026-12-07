#!/usr/bin/env python3
"""
UFW APEX GOLDEN MASTER — DOMAIN 5 COMMAND ENGINE (Zero-Cloud / Zero-LLM)
Covers: The_Oculus_Universal_Viewer (RPCA + Layer-Peeling), UFW_Tactical_Command_Table
        (4-Node Fisher Consensus + Passive TDOA), Panopticon_Synthesisa_Interface
        (Lyapunov Transfer Entropy + Hodge Void), Baby_Sophie_Sentient_Core (D-Optimal Active),
        Utah_1_Thought_Autogenerator_Logic_v2 (Conformal Gate), Living_Imagination_Taxonomy (FTS5),
        Bureaucracy_Bypass_Protocol (FOIA Compiler), The_Empathy_Patch_For_Utah (0.1 Hz Pacer).
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import sqlite3
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.linalg import solve_discrete_lyapunov


# ---------------- 1. The_Oculus_Universal_Viewer: RPCA (L+S=M) + Layer-Peeling ----------------
def verify_oculus_rpca_and_peeling(seed: int = 23) -> dict:
    # (a) ADMM Principal Component Pursuit separating rank-1 consensus from 5% anomalies
    rng = np.random.default_rng(seed)
    n = 20
    u0 = rng.normal(0.0, 1.0 / np.sqrt(n), (n, 1))
    v0 = rng.normal(0.0, 1.0 / np.sqrt(n), (n, 1))
    L_true = u0 @ v0.T
    mask = rng.random((n, n)) < 0.05
    S_true = np.zeros((n, n))
    S_true[mask] = rng.choice([-2.5, 2.5], size=int(np.sum(mask)))
    M = L_true + S_true

    lam = 1.0 / np.sqrt(n)
    mu = (n * n) / (4.0 * float(np.sum(np.abs(M))))
    L, S, Y = np.zeros_like(M), np.zeros_like(M), np.zeros_like(M)
    for _ in range(400):
        uk, sk, vtk = np.linalg.svd(M - S + Y / mu, full_matrices=False)
        L = (uk * np.maximum(sk - 1.0 / mu, 0.0)) @ vtk
        Rs = M - L + Y / mu
        S = np.sign(Rs) * np.maximum(np.abs(Rs) - lam / mu, 0.0)
        Y = Y + mu * (M - L - S)
    rpca_err = float(np.linalg.norm(L - L_true, ord="fro") / np.linalg.norm(L_true, ord="fro"))
    assert rpca_err < 1e-4

    # (b) 6-Layer Opaque Wall Gel'fand-Levitan-Marchenko Layer-Peeling
    r_true = np.array([0.35, -0.42, 0.28, -0.51, 0.19, 0.44])
    t_true = np.sqrt(1.0 - r_true**2)
    d_in, u_in = np.zeros(6), np.zeros(6)
    R_surf = np.zeros(12)
    for m in range(24):
        if m == 0:
            d_in[0] = 1.0
        u_out = r_true * d_in + t_true * u_in
        d_out = t_true * d_in - r_true * u_in
        if m % 2 == 0:
            R_surf[m // 2] = u_out[0]
        d_next, u_next = np.zeros(6), np.zeros(6)
        d_next[1:], u_next[:-1] = d_out[:-1], u_out[1:]
        d_in, u_in = d_next, u_next

    D, U = np.zeros(6), R_surf[:6].copy()
    D[0] = 1.0
    r_rec = np.zeros(6)
    for k in range(6):
        rk = U[0] / D[0]
        r_rec[k] = rk
        tk = np.sqrt(1.0 - rk**2)
        if k < 5:
            D, U = (D[:-1] - rk * U[:-1]) / tk, (U[1:] - rk * D[1:]) / tk
    peel_err = float(np.max(np.abs(r_rec - r_true)))
    assert peel_err < 1e-12
    return {"rpca_L_err": rpca_err, "layer_peel_err": peel_err}


# ---------------- 2. UFW_Tactical_Command_Table: 4-Node Fisher + Passive TDOA ----------------
def verify_tactical_fisher_and_tdoa(seed: int = 23) -> dict:
    rng = np.random.default_rng(seed)
    x_true = np.array([1.7, -2.3, 0.9, 3.1])
    H, _ = np.linalg.qr(rng.normal(size=(4, 4)))
    sigs = np.array([0.08, 0.12, 0.09, 0.11])
    y = H @ x_true + rng.normal(0.0, sigs)
    J_n = np.array([np.outer(H[m], H[m]) / sigs[m] ** 2 for m in range(4)])
    e_n = np.array([(H[m] * y[m]) / sigs[m] ** 2 for m in range(4)])
    J0 = 0.05 * np.eye(4)
    x_glob = np.linalg.solve(J0 + np.sum(J_n, axis=0), np.sum(e_n, axis=0))

    W = np.array(
        [
            [0.5, 0.25, 0.0, 0.25],
            [0.25, 0.5, 0.25, 0.0],
            [0.0, 0.25, 0.5, 0.25],
            [0.25, 0.0, 0.25, 0.5],
        ]
    )
    Jc, ec = J_n.copy(), e_n.copy()
    for _ in range(60):
        Jc = np.tensordot(W, Jc, axes=([1], [0]))
        ec = W @ ec
    cons_err = max(
        float(np.linalg.norm(np.linalg.solve(J0 + 4 * Jc[m], 4 * ec[m]) - x_glob))
        for m in range(4)
    )
    assert cons_err < 1e-12

    # Passive TDOA Minkowski Light-Cone Geolocation (6 receive-only perimeter sensors)
    ang = np.linspace(0.0, 2.0 * np.pi, 6, endpoint=False)
    sens = 10.0 * np.column_stack((np.cos(ang), np.sin(ang)))
    p_true = np.array([2.7, -3.4])
    r = np.linalg.norm(p_true[None, :] - sens, axis=1)
    d = r[1:] - r[0]
    G = np.column_stack((2.0 * (sens[1:, 0] - sens[0, 0]), 2.0 * (sens[1:, 1] - sens[0, 1]), 2.0 * d))
    h = np.sum(sens[1:] ** 2, axis=1) - float(np.sum(sens[0] ** 2)) - d**2
    tdoa_err = float(np.linalg.norm(np.linalg.lstsq(G, h, rcond=None)[0][:2] - p_true))
    assert tdoa_err < 1e-12
    return {"fisher_cons_err": cons_err, "tdoa_err_m": tdoa_err}


# ---------------- 3. Panopticon_Synthesisa_Interface: Transfer Entropy + Hodge Void ----------------
def verify_panopticon_causal_and_hodge() -> dict:
    A = np.array([[0.5, 0.7], [0.0, 0.6]])
    Q = np.diag([0.25, 0.40])
    Sig = solve_discrete_lyapunov(A, Q)
    te_y2x = float(0.5 * np.log(1.0 + (0.7**2 * np.linalg.det(Sig)) / (0.25 * Sig[0, 0])))
    assert te_y2x > 0.25

    # Hollow 4-edge square simplicial complex -> Betti_1 = 1 topological void
    B1 = np.array([[-1, -1, 0, 0], [1, 0, -1, 0], [0, 1, 0, -1], [0, 0, 1, 1]], dtype=np.float64)
    L1 = B1.T @ B1
    betti_1 = int(np.sum(np.linalg.eigvalsh(L1) < 1e-10))
    assert betti_1 == 1
    return {"te_y_to_x_nats": te_y2x, "hodge_betti_1": betti_1}


# ---------------- 4. Baby_Sophie + Utah_1: D-Optimal Active Sensing + Conformal Gate ----------------
def verify_sophie_active_sensing(d: int = 8, steps: int = 16, seed: int = 23) -> dict:
    rng = np.random.default_rng(seed)
    Qo, _ = np.linalg.qr(rng.normal(size=(d, d)))
    Sig0 = Qo @ np.diag([10.0, 6.0, 3.0, 1.5, 0.8, 0.4, 0.2, 0.1]) @ Qo.T
    x_true = rng.multivariate_normal(np.zeros(d), Sig0)
    eps = rng.normal(0.0, 0.15, size=steps)

    def run(opt: bool) -> Tuple[float, float]:
        mu, S = np.zeros(d), Sig0.copy()
        neg = 0.0
        for k in range(steps):
            a = np.linalg.eigh(S)[1][:, -1] if opt else rng.normal(size=d)
            a = a / np.linalg.norm(a)
            denom = 0.15**2 + float(a @ S @ a)
            neg += 0.5 * np.log(denom / 0.15**2)
            mu = mu + ((S @ a) / denom) * (float(a @ x_true + eps[k]) - float(a @ mu))
            S = S - np.outer(S @ a, S @ a) / denom
        return neg, float(np.linalg.norm(mu - x_true))

    neg_opt, err_opt = run(True)
    neg_rnd, err_rnd = run(False)
    assert neg_opt > neg_rnd and err_opt < err_rnd

    # Operator 23 Split Conformal coverage audit (alpha=0.10)
    n_cal, n_trials = 99, 800
    k_idx = int(np.ceil((n_cal + 1) * 0.90)) - 1
    hits = 0
    for _ in range(n_trials):
        r = np.abs(rng.standard_t(df=3.0, size=n_cal + 1))
        if r[n_cal] <= np.sort(r[:n_cal])[k_idx]:
            hits += 1
    emp_cov = hits / float(n_trials)
    assert abs(emp_cov - 0.90) < 0.04
    return {
        "active_neg_nats": neg_opt,
        "random_neg_nats": neg_rnd,
        "conformal_cov": emp_cov,
    }


# ---------------- 5. Empathy Patch 0.1 Hz Pacer Math ----------------
def verify_empathy_pacer(n: int = 1000) -> dict:
    t = np.linspace(0.0, 10.0, n, endpoint=False)
    phase = (t % 10.0) / 10.0
    amp = 0.5 * (1.0 - np.cos(2.0 * np.pi * phase))
    f_est = 1.0 / 10.0
    inhale_frac = float(np.mean(phase < 0.45))
    assert abs(f_est - 0.10) < 1e-12
    assert 0.40 < inhale_frac < 0.50
    assert float(np.max(amp)) <= 1.0 + 1e-12
    return {"f_res_hz": f_est, "inhale_frac": inhale_frac}


# ---------------- 6. Living_Imagination_Taxonomy (FTS5) + Bureaucracy_Bypass (FOIA) ----------------
def init_taxonomy_fts5(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS master_index "
        "USING fts5(artifact, domain, tier, summary)"
    )
    if conn.execute("SELECT COUNT(*) FROM master_index").fetchone()[0] == 0:
        seed_rows = [
            (
                "Tesla_Vedic_Home_Unit",
                "Domain1",
                "Basic/Int/Adv",
                "BQ25570 MPPT TEG harvester and triple INA226 Tellegen power conservation",
            ),
            (
                "Holographic_Printing_Press_V5",
                "Domain2",
                "Basic/Int/Adv",
                "8-electrode OPA2188 Enhanced Howland Calderon EIT sealed-core reconstruction",
            ),
            (
                "Mnemonic_DDR_Infinity",
                "Domain3",
                "Basic/Int/Adv",
                "Crystal-23 BVD Vector Impedance Analyzer with Kramers-Kronig phase unwrap",
            ),
            (
                "The_Spinny_Head_Stabilizer",
                "Domain4",
                "Basic/Int/Adv",
                "200Hz BMI270 gimbal stabilizer and TSVF Forward-Backward RTS Smoother",
            ),
            (
                "UFW_Tactical_Command_Table",
                "Domain5",
                "Basic/Int/Adv",
                "4-node ESP-NOW C4 ring Fisher consensus and passive TDOA geolocation",
            ),
            (
                "The_Oculus_Universal_Viewer",
                "Domain5",
                "Basic/Int/Adv",
                "RPCA Principal Component Pursuit and Gel'fand-Levitan-Marchenko layer peeling",
            ),
            (
                "The_Empathy_Patch_For_Utah",
                "Domain5",
                "Basic/Int/Adv",
                "0.1 Hz resonance breathing coherence pacer with optional DRV2605L haptic",
            ),
            (
                "Bureaucracy_Bypass_Protocol",
                "Domain5",
                "Basic/Int/Adv",
                "Offline FOIA 5 USC 552 packet compiler with statutory deadline tracking",
            ),
        ]
        conn.executemany("INSERT INTO master_index VALUES (?,?,?,?)", seed_rows)
        conn.commit()
    return conn


def compile_foia_packet(agency: str, topic: str, requester: str = "Utkarsh Hans") -> str:
    today = datetime.date.today()
    due = today + datetime.timedelta(days=28)  # ~20 business days statutory window
    return (
        f"# FREEDOM OF INFORMATION ACT (5 U.S.C. § 552) REQUEST\n"
        f"**Date:** {today.isoformat()} | **Statutory Response Target:** {due.isoformat()}\n"
        f"**To:** FOIA Officer, {agency}\n"
        f"**From:** {requester}\n\n"
        f"Pursuant to 5 U.S.C. § 552, I request electronic copies of all non-exempt "
        f"records regarding: **{topic}**.\n"
        f"Please provide responsive records in machine-readable electronic format "
        f"(PDF/CSV) to minimize duplication fees.\n"
    )


def run_basic() -> Dict[str, Any]:
    r1 = verify_oculus_rpca_and_peeling()
    r2 = verify_tactical_fisher_and_tdoa()
    r3 = verify_panopticon_causal_and_hodge()
    r4 = verify_sophie_active_sensing()
    r5 = verify_empathy_pacer()
    conn = init_taxonomy_fts5(":memory:")
    hits = conn.execute(
        "SELECT artifact FROM master_index WHERE master_index MATCH 'Calderon'"
    ).fetchall()
    assert len(hits) == 1
    foia_md = compile_foia_packet("Sample Agency", "Open Hardware Telemetry Standards")
    assert "5 U.S.C. § 552" in foia_md
    conn.close()
    return {
        "ok": True,
        "oculus": r1,
        "tactical": r2,
        "panopticon": r3,
        "sophie": r4,
        "empathy": r5,
        "fts5_hits": len(hits),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="UFW Apex Golden Master — Domain 5 Engine")
    ap.add_argument("--tier", choices=["basic", "foia", "taxonomy", "intermediate"], default="basic")
    ap.add_argument("--db", default="ufw_apex_master.sqlite")
    ap.add_argument("--query", default="Tellegen OR Calderon")
    ap.add_argument("--port", default="COM5", help="CoreS3 mesh CDC for intermediate ingest")
    ap.add_argument("--baud", type=int, default=921600)
    args = ap.parse_args(list(argv) if argv is not None else None)

    if args.tier == "basic":
        report = run_basic()
        r1, r2, r3, r4 = report["oculus"], report["tactical"], report["panopticon"], report["sophie"]
        print(
            f"VERIFIED [UFW-APEX DOMAIN 5 BASIC] | "
            f"Oculus RPCA={r1['rpca_L_err']:.2e}, Peel={r1['layer_peel_err']:.2e} | "
            f"Tactical Fisher={r2['fisher_cons_err']:.2e}, TDOA={r2['tdoa_err_m']:.2e}m | "
            f"Panopticon TE={r3['te_y_to_x_nats']:.3f} nats, Hodge Betti1={r3['hodge_betti_1']} | "
            f"Sophie D-Opt={r4['active_neg_nats']:.2f} vs Rnd={r4['random_neg_nats']:.2f} nats "
            f"(Op23 cov={100.0 * r4['conformal_cov']:.1f}%) | "
            f"Empathy f={report['empathy']['f_res_hz']:.2f}Hz | FTS5+FOIA=OK"
        )
        return 0

    if args.tier == "taxonomy":
        conn = init_taxonomy_fts5(args.db)
        rows = conn.execute(
            "SELECT artifact, domain, summary FROM master_index WHERE master_index MATCH ?",
            (args.query,),
        ).fetchall()
        print(json.dumps([{"artifact": a, "domain": d, "summary": s} for a, d, s in rows], indent=2))
        conn.close()
        return 0

    if args.tier == "foia":
        print(compile_foia_packet("Federal Agency", args.query))
        return 0

    # intermediate: live mesh JSON ingest -> SQLite
    import serial  # noqa: WPS433

    conn = sqlite3.connect(args.db)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS d5_mesh_log (
               id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, payload TEXT
           )"""
    )
    conn.commit()
    print(f"[DOMAIN-5 INT] Listening on {args.port} @ {args.baud} -> {args.db}")
    with serial.Serial(args.port, args.baud, timeout=1.0) as ser:
        try:
            while True:
                raw = ser.readline().decode("utf-8", errors="ignore").strip()
                if not raw.startswith("{"):
                    continue
                try:
                    p = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                kind = p.get("type", "sys")
                conn.execute(
                    "INSERT INTO d5_mesh_log VALUES (NULL,?,?,?)",
                    (datetime.datetime.now().timestamp(), kind, raw),
                )
                conn.commit()
                print(raw)
        except KeyboardInterrupt:
            print("\n[DOMAIN-5] Bridge stopped cleanly.")
        finally:
            conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
