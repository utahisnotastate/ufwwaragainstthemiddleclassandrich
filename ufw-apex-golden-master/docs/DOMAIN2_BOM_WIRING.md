# Domain 2 — Imaging & Diffusion BOM, Wiring, Safety Boundary

**Batch B2** covers Holographic Printing Press V5 (EIT), Bio-Alchemist NIR DOT, Molecular Cornucopia (AS7341), and Cellular Regenesis Chamber (PWM lighting — **phantom simulation only**).

> **IEC / clinical boundary:** Everything in this domain is specified for **saline phantoms, color tiles, and bench rigs on an isolated workbench**. It is **not** a medical electrical (ME) system. Do **not** attach electrodes or optical applicators to human subjects without a full **IEC 60601-1** isolation design, risk management (ISO 14971), and regulatory approval.

## Tier hardware map

| Tier | Hardware | Role |
|------|----------|------|
| Basic | None | Python solvers only (`domain2_imaging_bio.py --tier basic`) |
| Intermediate | M5Stack CoreS3 + minimal mux + one sensor | USB-CDC telemetry → SQLite |
| Advanced | Full BOM below | EIT injection + NIR lock-in + spectral loop |

## Bill of materials (Advanced bench)

| Qty | Part | Notes |
|-----|------|-------|
| 1 | M5Stack CoreS3 | Main MCU, USB-CDC host link |
| 1 | AD9833 module | 2 kHz sinusoidal EIT injection (phantom drive) |
| 1 | MCP23017 I²C GPIO expander | Electrode / 4067 enable mux (address `0x20`) |
| 2 | CD74HC4067 16-ch mux | Optional advanced electrode scan (via MCP GPIO) |
| 1 | Howland current pump (bench) | Constant-current injection **≤ 1 mA** into saline phantom |
| 1 | Adafruit AS7341 breakout | 10-band spectral sensing (Cornucopia) |
| 1 | BPW34 + 850 nm LED | NIR diffuse bench path (not tissue-rated) |
| 1 | Saline phantom tank | K₄ 4-electrode agility phantom or DIY PET tank |
| 4 | Stainless bench electrodes | **Never** reuse clinical ECG electrodes |
| 2 | 660 nm + 850 nm LED (3.3 V) | Chamber PWM lighting — low power indicators |
| 1 | TVS + PPTC on injection path | Domain 1-style fault containment |
| 1 | Shielded USB cable | Host ↔ CoreS3 only |

## CoreS3 wiring (firmware `m5_utah_domain2_imaging`)

| Signal | GPIO / bus | Destination |
|--------|------------|-------------|
| I²C SDA | 2 | AS7341 SDA, MCP23017 SDA |
| I²C SCL | 1 | AS7341 SCL, MCP23017 SCL |
| AD9833 FSYNC | 10 | AD9833 `FSYNC` (keep off I²C SCL GPIO1) |
| AD9833 SCLK | 15 | AD9833 `SCLK` |
| AD9833 MOSI | 16 | AD9833 `SDATA` |
| NIR ADC in | 9 | BPW34 (divider + op-amp if needed, **≤ 3.3 V**) |
| LED 660 nm PWM | 11 | Current-limit resistor → LED cathode |
| LED 850 nm PWM | 12 | NIR source / indicator |
| Chamber PWM | 13 | Phantom enclosure lighting rail |

**Common ground:** Star-ground at CoreS3 backplane. Keep injection return off sensor analog ground where possible; use instrumentation amplifier on EIT sense if injection shares a tank.

### MCP23017 → mux enables (example)

| MCP pin | Function |
|---------|----------|
| GPA0–GPA3 | EIT electrodes 0–3 enable (K₄ sealed bench) |
| GPB0–GPB3 | CD74HC4067 `EN` lines (advanced 16-tap scan) |

### AS7341

- `3V3`, `GND`, `SDA`, `SCL` only — default address `0x39`.
- Shield I²C away from AD9833 ribbon; series 100 Ω optional.

### AD9833 EIT drive

- Output through **series 1 kΩ** into Howland pump input.
- **No direct connection** to subject or electrodes without current limiter verified on bench.

## USB-CDC telemetry protocol (host bridge)

Lines emitted by firmware (comma-separated):

| Prefix | Fields | Python channel |
|--------|--------|----------------|
| `NIR,I,Q` | in-phase / quadrature lock-in | `NIR` |
| `EIT,v0,v1,v2,v3` | four electrode sense voltages | `EIT` |
| `SPEC,c0..c9` | AS7341 channels | `SPEC` |
| `CHAMBER,duty` | PWM duty 0–255 | `CHAMBER` |

Host capture:

```bash
py -3 python_rv_core/domain2_imaging_bio.py --tier intermediate --port COM5 --dwell 10
py -3 python_rv_core/domain2_imaging_bio.py --tier advanced --port COM5   # live EIT GN
```

SQLite default: `data/domain2_telemetry.sqlite`

## Safety boundary checklist (IEC-oriented bench)

1. **No mains** on the phantom tank — use USB/battery-powered CoreS3 only during bring-up.
2. **Galvanic isolation:** Treat the phantom as **SELV** (≤ 12 V, ≤ 1 mA injection). Add medical-grade isolation if the design ever crosses to a patient application (new design, new review).
3. **Optical:** NIR LEDs are **Class 1 LED product** only when mechanically enclosed; do not aim collimated 850 nm at eyes.
4. **Laser/NIR disclaimer:** Regenesis chamber PWM simulates rollback **in silico** on the host; firmware LEDs are **not** therapeutic emitters.
5. **EIT injection:** Use saline phantoms with known conductivity; abort if electrode voltage exceeds **±1.5 V** at ADC sense.
6. **Software interlock:** Firmware comments + host docs require `MODE` commands — no autostart on human-facing hardware.
7. **Data:** Telemetry SQLite is local-only; no cloud upload in Apex Golden Master.

## Bring-up order

1. Flash `firmware/m5_utah_domain2_imaging` (PlatformIO env `m5stack-cores3`).
2. Open serial monitor @ 115200; confirm banner and `# AS7341 ready` or warnings.
3. `MODE SPEC` — verify ten channel counts change with a white card.
4. `MODE NIR` + `ZERO` — block/unblock 850 nm path; watch `I/Q`.
5. `MODE EIT` — saline phantom only; compare to Python `--tier advanced` live reconstruction.
6. `MODE CHAMBER` + `DUTY 64` — verify low-power LED conduction on dummy load.

## Related artifacts

- Python: `python_rv_core/domain2_imaging_bio.py`
- Matrix row: `docs/MASTER_24_ARTIFACT_MATRIX.md` (B2)
- Domain 1 isolation reference: `docs/DOMAIN1_BOM_WIRING.md` (when present)