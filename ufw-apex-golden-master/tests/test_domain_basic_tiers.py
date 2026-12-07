"""Zero-hardware verification gate for Apex Domains 1–3 (basic tier)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RV = ROOT / "python_rv_core"


def _run_basic(script: str) -> None:
    proc = subprocess.run(
        [sys.executable, str(RV / script), "--tier", "basic"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr


def test_domain1_basic_cli():
    _run_basic("domain1_energy_resonance.py")


def test_domain2_basic_cli():
    _run_basic("domain2_imaging_bio.py")


def test_domain3_basic_cli():
    _run_basic("domain3_crystal_entropy.py")


def test_domain4_basic_cli():
    _run_basic("domain4_mechatronics.py")


def test_domain5_basic_cli():
    _run_basic("domain5_command_suite.py")
