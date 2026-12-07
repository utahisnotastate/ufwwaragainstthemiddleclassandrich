# Commercial Vectors (Batches 1–4)

Open-source hardware SKUs grounded in Apex Domain BOMs. Figures are planning estimates only.

## FluxDeck-23 (Domain 1)

**Stack:** BQ25570 + triple INA226 Tellegen plane + AD9833 + DRV8833 + dual INA128 coil analyzer on 54×54 mm M5-Bus PCB with planar bifilar spirals.

| Metric | Estimate |
|--------|----------|
| PCBA BOM @ 100 | ~$24–$28 |
| MSRP | $139–$179 |
| Companion pack | $29 KiCad/Gerber + OpenSCAD |

## OptoTomo-23 (Domain 2)

**Stack:** 8-electrode Howland EIT + 850 nm NIR lock-in + AS7341 spectrometer on 65×65 mm carrier + snap-in Calderón phantom board.

| Metric | Estimate |
|--------|----------|
| PCBA BOM @ 100 | ~$28–$32 |
| MSRP | $169–$219 |

**Safety:** Sold only for phantom/bench inverse-problems labs — not a medical device.

## QuartzKey-23 (Domain 3)

**Stack:** RP2350 USB-C stick with quartz/thermal XOR entropy, MCP4922 double-well SR primer, Psi-Lamp CUSUM LEDs. Optional CoreS3 QuartzLab-23 Pro VNA base.

| SKU | PCBA BOM @ 100 | MSRP |
|-----|----------------|------|
| QuartzKey-23 stick | ~$8.20 | $69 |
| QuartzLab-23 Pro base | ~$16.80 | $149 |

## MonoTorq-23 (Domain 4)

**Stack:** DRV8871 + AS5600 + INA226 on a 38 mm circular PCB behind a 37GB-520 gearmotor, snapping into the bottom bay of the Victory Monolith Faraday tower (gimbal servos optional).

| Metric | Estimate |
|--------|----------|
| PCBA + motor BOM @ 100 | ~$18.50 |
| MSRP | $99–$129 |
| Digital upsell | $29 OpenSCAD Monolith + cycloidal STL/STEP pack |

## Licensing

Firmware and `python_rv_core` ship MIT-compatible with the parent UFW repository. Zero cloud SaaS — local Python/SQLite only.
