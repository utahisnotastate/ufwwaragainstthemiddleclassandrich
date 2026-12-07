# Hardware CAD — Apex Golden Master

OpenSCAD and PCB notes for printable / fabbed Domain benches.

## Domain 3 (Crystal & Entropy)

- Reuse archive geometry: `Mnemonic_DDR_Infinity/Akashic_Stick.scad`, `The_Event_Horizon_Processor/Singularity_Core.scad`
- Pico 2 carrier: 50.8 mm pitch mounting holes; keep MCP4922 within 50 mm of Pico for SPI integrity
- Crystal foot: HC-49 holder over ground pour; guard ring on sense nodes for VNA Advanced tier

## Domain 4 (Mechatronics)

**Primary file:** [`ufw_victory_monolith.scad`](ufw_victory_monolith.scad)

| `render_part` | Output |
|---------------|--------|
| `"bay"` | Stackable Faraday bay with 12.7 mm copper-tape channels |
| `"top_bezel"` | CoreS3 flush display bezel + N52 magnet pockets |
| `"cycloid_rotor"` | 10:1 cycloidal disk (N=11 pins) |
| `"all"` | Layout of bay + bezel + rotor |

Print: PETG/PLA+, 0.20 mm layer, 0.40 mm nozzle, no supports. Bond 50 µm copper tape into foil channels and star-ground to the 12 V return.

## PCB

- Intermediate Domain 3: single-sided protoboard acceptable (3.3 V only)
- Advanced VNA: 2-layer, 50 Ω stimulus optional; Si5351A + AD8302 module on jumper harness first
- Domain 4 MonoTorq: 38 mm circular DRV8871 + AS5600 + INA226 carrier behind 37GB-520

## Toolchain

- OpenSCAD 2021.01+
- KiCad 8 optional for custom carriers
