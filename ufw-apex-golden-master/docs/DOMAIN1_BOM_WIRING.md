# Domain 1 — Energy & Resonance BOM & Wiring

Bench stack for **Tesla Vedic**, **Psychotronic ULF**, **Einstein–Rosen bridge**, and **Zero-Point GPU DSP** on M5Stack CoreS3 (Apex v2.0 carrier).

## Bill of Materials

| Qty | Ref | Part | Role | Notes |
|-----|-----|------|------|-------|
| 1 | U1 | M5Stack CoreS3 | Dual-core host + USB-CDC | Flash `m5_utah_apex_kernel` |
| 3 | U2–U4 | INA226 (I2C) | Triple-bus audit | Addr straps **0x40 / 0x41 / 0x44** |
| 1 | U5 | AD9833 module | DDS drive / lock tones | 3.3 V logic, 25 MHz MCLK |
| 1 | U6 | DRV8833 | H-bridge enable / bifilar drive | **Enable only** on bench; motors optional |
| 1 | U7 | BQ25570 (adv.) | MPPT cold-start harvester | Advanced tier; after supercap pre-charge |
| 2 | L1–L2 | Bifilar coil pair | Psychotronic reciprocity | Low Z; fuse before H-bridge |
| 1 | C1 | Supercap 4.7–10 F | Tellegen storage bus | Pre-charge resistor required |
| 3 | F1–F3 | PPTC 0.25–0.5 A | Branch overcurrent | One per INA226 shunt leg |
| 3 | D1–D3 | SMAJ5.0A TVS | Bus clamp | Across each monitored rail |
| 2 | D4–D5 | Schottky (SS14 class) | Rectenna / harvester | Knee < 0.35 V @ 1 mA |
| 1 | R1 | 10 kΩ + 10 nF | ADC / UART RC filter | External logger on UART ADC link |

## CoreS3 Pin Wiring

| Signal | GPIO | Connect to |
|--------|------|------------|
| I2C1 SDA | **2** | INA226 SDA (all three, common bus) |
| I2C1 SCL | **1** | INA226 SCL |
| DDS SCK | **18** | AD9833 SCLK |
| DDS MOSI | **17** | AD9833 SDATA |
| DDS FSYNC | **7** | AD9833 FSYNC |
| HBRIDGE_EN | **5** | DRV8833 nSLEEP / EN (via 100 Ω) |
| ULF_GATE | **6** | Schmitt buffer → MOSFET / LED probe (7.830 Hz) |
| ADC UART TX | **8** | External ADC RX (3.3 V only) |
| ADC UART RX | **9** | External ADC TX |

**Power:** Common ground between CoreS3, DDS, INA226, and DRV8833. Do **not** back-feed USB 5 V into the harvester supercap without isolation diode.

## Safety Rules (mandatory)

1. **PPTC + TVS** on every INA226 shunt branch before the resonant / harvest bus.
2. **Pre-charge** supercap through 100–470 Ω; verify polarity with DMM — reverse polarity destroys BQ25570.
3. **ADC / UART** external front-end: clamp to 3.3 V (`BAT54` to 3V3/GND); never exceed CoreS3 GPIO abs max (3.6 V).
4. **DRV8833 / bifilar coils:** enable only after ULF/DDS frequency confirmed; start at low duty; hands clear of rotating or vibrating fixtures.
5. **Schumann 7.83 Hz** is a logic gate for bench instrumentation — not a medical or neuromodulation device.
6. Disconnect **HBRIDGE_EN** (GPIO 5 low) before rewiring Port A.

## Address & Bus Map

| INA226 | I2C addr | Typical net |
|--------|----------|-------------|
| Harvest / supercap | 0x40 | Tellegen storage leg |
| Rectenna / input | 0x41 | MPPT input |
| Load / sink | 0x44 | Audit return |

## USB-CDC CLI (firmware)

| Command | Action |
|---------|--------|
| `ART TELLEGEN` | Tesla Vedic Tellegen audit mode |
| `ART ULF` | Psychotronic 7.830 Hz ULF + DDS |
| `ART RES` | Resonant bridge H-bridge tone |
| `ART ZPGPU` | On-chip 32-pt DCT ISTA flux denoise |
| `FREQ <hz>` | AD9833 setpoint |
| `TRACK ON` / `TRACK OFF` | Fractional MPPT shim on INA 0x40 |
| `STOP` | Safe idle (ULF off, H-bridge disabled) |
| `STATUS` | JSON telemetry snapshot |

## Python Basic Tier (no hardware)

```bash
cd ufw-apex-golden-master
py -3 python_rv_core/domain1_energy_resonance.py --tier basic
```

Intermediate / advanced: add `--port COMx` and optional `--db apex_domain1.sqlite`.