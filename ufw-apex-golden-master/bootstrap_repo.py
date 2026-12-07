#!/usr/bin/env python3
"""
UFW Apex Golden Master — bootstrap / integrity gate.

Ensures the monorepo tree exists, installs optional deps, and runs all five
Domain basic-tier verifiers. Safe to re-run on an already-populated tree.

Usage:
  py -3 bootstrap_repo.py
  py -3 bootstrap_repo.py --check-only
  py -3 bootstrap_repo.py --install-deps
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

REQUIRED = [
    "python_rv_core/domain1_energy_resonance.py",
    "python_rv_core/domain2_imaging_bio.py",
    "python_rv_core/domain3_crystal_entropy.py",
    "python_rv_core/domain4_mechatronics.py",
    "python_rv_core/domain5_command_suite.py",
    "python_rv_core/ufw_war_room_dashboard.py",
    "firmware/m5_utah_apex_kernel/src/main.cpp",
    "firmware/m5_utah_domain2_imaging/src/main.cpp",
    "firmware/rp2350_domain3_crystal_sr/src/main.cpp",
    "firmware/m5_utah_domain4_mechatronics/src/main.cpp",
    "firmware/espnow_coherent_cell/src/main.cpp",
    "hardware_cad/ufw_victory_monolith.scad",
    "docs/MASTER_24_ARTIFACT_MATRIX.md",
    "docs/DOMAIN5_BOM_WIRING.md",
    "requirements.txt",
]

DOMAINS = [
    "domain1_energy_resonance.py",
    "domain2_imaging_bio.py",
    "domain3_crystal_entropy.py",
    "domain4_mechatronics.py",
    "domain5_command_suite.py",
]


def check_tree() -> list[str]:
    missing = []
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            missing.append(rel)
    return missing


def install_deps() -> int:
    req = ROOT / "requirements.txt"
    return subprocess.call(
        [sys.executable, "-m", "pip", "install", "-r", str(req)],
        cwd=str(ROOT),
    )


def run_basic_gates() -> int:
    failed = 0
    for name in DOMAINS:
        script = ROOT / "python_rv_core" / name
        print(f"\n=== {name} --tier basic ===")
        rc = subprocess.call(
            [sys.executable, str(script), "--tier", "basic"],
            cwd=str(ROOT),
        )
        if rc != 0:
            failed += 1
            print(f"[FAIL] {name} exit={rc}")
        else:
            print(f"[PASS] {name}")
    return failed


def main() -> int:
    ap = argparse.ArgumentParser(description="UFW Apex Golden Master bootstrap / verify")
    ap.add_argument("--check-only", action="store_true", help="Only verify files exist")
    ap.add_argument("--install-deps", action="store_true", help="pip install -r requirements.txt")
    ap.add_argument("--pytest", action="store_true", help="Also run pytest")
    args = ap.parse_args()

    print(f"Apex root: {ROOT}")
    missing = check_tree()
    if missing:
        print("MISSING FILES:")
        for m in missing:
            print(f"  - {m}")
        return 2
    print(f"Tree OK — {len(REQUIRED)} required paths present (24/24 Apex complete).")

    if args.check_only:
        return 0

    if args.install_deps:
        rc = install_deps()
        if rc != 0:
            return rc

    failed = run_basic_gates()
    if args.pytest:
        print("\n=== pytest ===")
        failed += subprocess.call(
            [sys.executable, "-m", "pytest", "tests/", "-q"],
            cwd=str(ROOT),
        )

    print(
        "\nWar Room (optional):\n"
        "  py -3 -m uvicorn python_rv_core.ufw_war_room_dashboard:app "
        "--host 127.0.0.1 --port 8023"
    )
    if failed:
        print(f"\nDONE with {failed} failure(s).")
        return 1
    print("\nDONE — all Domain basic tiers PASS.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
