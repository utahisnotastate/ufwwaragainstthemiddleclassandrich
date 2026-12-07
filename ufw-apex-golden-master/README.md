# UFW Apex Golden Master

Zero-cloud, World-A reengineering of the UFW arsenal into a unified monorepo.

**Status: Batches 1–5 complete — all 24 artifacts mapped to Basic / Intermediate / Advanced tiers.**

| Tier | What you get | Hardware |
|------|--------------|----------|
| **Basic** | Deterministic NumPy/SciPy/SymPy inverse solvers | None |
| **Intermediate** | Single-MCU / mesh bench + USB-CDC telemetry | CoreS3 / RP2350 / AtomS3 |
| **Advanced** | Sweeps, reconstruction, RTS export, live War Room | Full Domain BOM |

## Relationship to `M5-Utah/`

| Layer | Role |
|-------|------|
| [`M5-Utah/`](../M5-Utah/) | Flux JIT manifests + Lazarus Kernel (plug-and-play modes) |
| **`ufw-apex-golden-master/`** | Apex physics engines + Domain firmware + RV operators |

## Master Zero-LLM Verification Gate

```bash
cd ufw-apex-golden-master
py -3 -m pip install -r requirements.txt
py -3 python_rv_core/domain1_energy_resonance.py --tier basic
py -3 python_rv_core/domain2_imaging_bio.py      --tier basic
py -3 python_rv_core/domain3_crystal_entropy.py  --tier basic
py -3 python_rv_core/domain4_mechatronics.py     --tier basic
py -3 python_rv_core/domain5_command_suite.py    --tier basic
py -3 -m pytest tests/ -q
```

## War Room (air-gapped)

```bash
py -3 -m uvicorn python_rv_core.ufw_war_room_dashboard:app --host 127.0.0.1 --port 8023
# open http://127.0.0.1:8023
```

## Domains Shipped (Batches 1–5)

| Domain | Artifacts | Firmware | Python |
|--------|-----------|----------|--------|
| **1** Energy & Resonance | Tesla Vedic, ZP-GPU, Psychotronic, Einstein–Rosen | `m5_utah_apex_kernel/` | `domain1_energy_resonance.py` |
| **2** Imaging & Diffusion | HPP EIT, Bio-Alchemist DOT, Cornucopia MVES, Regenesis | `m5_utah_domain2_imaging/` | `domain2_imaging_bio.py` |
| **3** Crystal & Entropy | Mnemonic BVD, Event Horizon SR/TRNG, CDI HMM, Black Box | `rp2350_domain3_crystal_sr/` | `domain3_crystal_entropy.py` |
| **4** Mechatronics | Spinny Gimbal, Hyper Torque, Victory Monolith | `m5_utah_domain4_mechatronics/` | `domain4_mechatronics.py` |
| **5** Command Suite | Oculus, Tactical Mesh, Panopticon, Sophie, Taxonomy, FOIA, Empathy | `espnow_coherent_cell/` | `domain5_command_suite.py` + `ufw_war_room_dashboard.py` |

## Safety

- Domain 2: bench phantoms only (not medical).
- Domain 1/4: PPTC, TVS, star ground, stall cutoffs.
- Domain 3: 3.3 V Pico 2 rails only.
- Domain 5: FastAPI on localhost; per-node USB isolation for mesh.

## Docs

- [24-Artifact Master Matrix](docs/MASTER_24_ARTIFACT_MATRIX.md)
- [Domain 1–5 BOM & Wiring](docs/)
- [Commercial Vectors](docs/COMMERCIAL_VECTORS.md)
- [Migration M5-Utah → Apex](docs/MIGRATION_M5UTAH_TO_APEX.md)
