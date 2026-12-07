# Domain 3 — Crystal & Entropy BOM + Wiring

**Tier:** Intermediate = Raspberry Pi Pico 2 (RP2350) + MCP4922 SR primer; Advanced = Si5351A + AD8302 crystal VNA (Python Host).

**Safety:** 3.3 V logic only on Pico 2. Isolate any human-interface electrodes (CDI) with galvanic barriers — bench synthetic mode only in this tree.

## Bill of Materials (Intermediate Bench)

| Ref | Qty | Part | Notes |
|-----|-----|------|-------|
| U1 | 1 | Raspberry Pi Pico 2 (RP2350) | USB-CDC host bridge @ 115200 |
| U2 | 1 | MCP4922-E/SL (dual 12-bit DAC) | Stochastic-resonance primer |
| U3 | 1 | MCP6002 (optional buffer) | DAC output drive for comparator chain |
| U4 | 1 | LM393 or TLV3501 | Schmitt / threshold detector (Event Horizon analog front) |
| C1–C4 | 4 | 100 nF X7R | Pico + DAC decoupling |
| C5 | 1 | 10 µF electrolytic | Pico VSYS bulk |
| R1–R3 | 3 | 330 Ω | Psi-Lamp RGB LEDs |
| LED1 | 1 | RGB common-cathode or 3× discrete | Psi-Lamp status |
| Y1 | 1 | HC-49 6 MHz quartz (BVD target) | Mnemonic infinity bench resonator |
| J1 | 1 | USB micro / USB-C (per Pico 2 board) | Power + serial |

### Advanced add-ons (not required for Basic/Intermediate firmware)

| Ref | Part | Role |
|-----|------|------|
| U5 | Si5351A breakout | Programmable clock / VNA stimulus |
| U6 | AD8302 module | Log-ratio magnitude / phase for crystal sweep |
| U7 | 74LVC1G125 | Line buffering for SPI DAC if long leads |

## Pico 2 Pin Matrix

| GPIO | Function | Direction | Net / Device |
|------|----------|-----------|--------------|
| GP6 | PIO jitter tap (optional) | OUT | TRNG timing probe |
| GP12 | Psi-Lamp RED | OUT | LED anode via R1 |
| GP13 | Psi-Lamp GREEN | OUT | LED anode via R2 |
| GP14 | Psi-Lamp BLUE | OUT | LED anode via R3 |
| GP17 | MCP4922 CS | OUT | SPI0 CS |
| GP18 | MCP4922 SCK | OUT | SPI0 SCK |
| GP19 | MCP4922 MOSI | OUT | SPI0 SDI |
| GP20 | MCP4922 LDAC | OUT | DAC latch (can tie high if unused) |
| GP26 | ADC0 (optional) | IN | SR monitor / comparator output |
| GND | Ground | — | Common return |
| 3V3 | Logic rail | — | MCP4922 VDD (3.3 V) |

**USB:** Host talks to firmware via CDC (`monitor_speed = 115200` in `platformio.ini`).

## MCP4922 Wiring (SPI0 bit-bang)

| MCP4922 pin | Connect |
|-------------|---------|
| VDD, VREF | 3.3 V |
| VSS | GND |
| CS | GP17 |
| SCK | GP18 |
| SDI | GP19 |
| LDAC | GP20 (or 3.3 V if tied inactive) |
| SHDN | 3.3 V (active) |
| OUTA | SR node → optional buffer → comparator / monitor |
| OUTB | No-connect or bench monitor |

## Psi-Lamp (entropy quality indicator)

| LED | GPIO | Meaning |
|-----|------|---------|
| Green | GP13 | TRNG healthy (CUSUM below alarm) |
| Red | GP12 | Page CUSUM alarm / bias drift |
| Blue | GP14 | SR activity blink (core1 ticks) |

## Host CLI (USB serial)

| Command | Example | Effect |
|---------|---------|--------|
| SIGMA | `SIGMA 0.35` | Noise drive level for SR DAC |
| BIAS | `BIAS 2048` | 12-bit DAC midpoint bias |
| SWEEP | `SWEEP` | Enable sigma sweep on core1 timer |
| STOP | `STOP` | Halt SR timer updates |
| RESET | `RESET` | Clear CUSUM + bit counters |

Telemetry JSON (one object per line):

- `{"type":"SR", ...}` — DAC / sigma / tick count
- `{"type":"TRNG", ...}` — von Neumann bits, CUSUM, `source` = `software` or `pio`

## Flash firmware

```bash
cd firmware/rp2350_domain3_crystal_sr
pio run -e rpipico2 -t upload
pio device monitor -b 115200
```

## Python bridge

```bash
py -3 python_rv_core/domain3_crystal_entropy.py --tier basic
py -3 python_rv_core/domain3_crystal_entropy.py --tier intermediate --port COM5
```