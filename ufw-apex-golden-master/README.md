# UFW Apex Golden Master

Zero-cloud, World-A reengineering of the UFW arsenal into a unified monorepo.

Every mapped artifact ships in **three tiers**:

| Tier | What you get | Hardware |
|------|--------------|----------|
| **Basic** | Deterministic NumPy/SciPy/SymPy inverse solvers | None |
| **Intermediate** | Single-MCU bench MVP + USB-CDC telemetry | CoreS3 / RP2350 |
| **Advanced** | Mixed-signal sweep, Huber-IRLS, auto-lock, live reconstruction | Full Domain BOM |

## Relationship to `M5-Utah/`

| Layer | Role |
|-------|------|
| [`M5-Utah/`](../M5-Utah/) | Flux JIT manifests + Lazarus Kernel (plug-and-play modes) |
| **`ufw-apex-golden-master/`** | Apex v2.0 physics engines + Domain firmware + RV operators |

Keep both. M5-Utah = mode injection UX. Apex = verified Domain 1–3 measurement stacks.

## Quick Start (Basic Tier — no hardware)

```bash
cd ufw-apex-golden-master
py -3 -m pip install -r requirements.txt
py -3 python_rv_core/domain1_energy_resonance.py --tier basic
py -3 python_rv_core/domain2_imaging_bio.py --tier basic
py -3 python_rv_core/domain3_crystal_entropy.py --tier basic
py -3 -m pytest tests/ -q
```

## Domains Shipped (Batches 1–3)

| Domain | Artifacts | Firmware | Python |
|--------|-----------|----------|--------|
| **1** Energy & Resonance | Tesla Vedic, ZP-GPU, Psychotronic, Einstein–Rosen | `firmware/m5_utah_apex_kernel/` | `domain1_energy_resonance.py` |
| **2** Imaging & Diffusion | HPP V5 EIT, Bio-Alchemist DOT, Cornucopia MVES, Regenesis | `firmware/m5_utah_domain2_imaging/` | `domain2_imaging_bio.py` |
| **3** Crystal & Entropy | Mnemonic BVD, Event Horizon SR/TRNG, CDI HMM, Black Box Takens | `firmware/rp2350_domain3_crystal_sr/` | `domain3_crystal_entropy.py` |

Batches 4–5 (mechatronics, command suite) are scaffolded as stubs.

## Safety

- Domain 2 EIT/NIR/chamber: **bench phantoms only** — not for human tissue without IEC 60601-1 isolation.
- Domain 1 resonant bus: respect PPTC, TVS, and ADC clamp rules in docs.
- Domain 3 TRNG/SR: 3.3 V native Pico 2 rails only.

## Docs

- [24-Artifact Master Matrix](docs/MASTER_24_ARTIFACT_MATRIX.md)
- [Domain 1 BOM & Wiring](docs/DOMAIN1_BOM_WIRING.md)
- [Domain 2 BOM & Wiring](docs/DOMAIN2_BOM_WIRING.md)
- [Domain 3 BOM & Wiring](docs/DOMAIN3_BOM_WIRING.md)
- [Commercial Vectors](docs/COMMERCIAL_VECTORS.md)
