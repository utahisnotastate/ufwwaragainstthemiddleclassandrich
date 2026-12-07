# Hardware CAD — Apex Golden Master

OpenSCAD and PCB notes for printable / fabbed Domain benches.

## Domain 3 (Crystal & Entropy)

- Reuse archive geometry: `Mnemonic_DDR_Infinity/Akashic_Stick.scad`, `The_Event_Horizon_Processor/Singularity_Core.scad`
- Pico 2 carrier: 50.8 mm pitch mounting holes; keep MCP4922 within 50 mm of Pico for SPI integrity
- Crystal foot: HC-49 holder over ground pour; guard ring on sense nodes for VNA Advanced tier

## Domain 4 (Mechatronics — Batch 4)

- `Hyper_Torque_Actuator_V9` cycloidal shell — OpenSCAD parametric set TBD in this repo
- `The_UFW_Victory_Monolith` rack STL tiers — export from archive when Batch 4 ships

## PCB

- Intermediate Domain 3: single-sided protoboard acceptable (3.3 V only)
- Advanced VNA: 2-layer, 50 Ω stimulus optional; Si5351A + AD8302 module on jumper harness first

## Toolchain

- OpenSCAD 2021.01+
- KiCad 8 optional for custom carriers