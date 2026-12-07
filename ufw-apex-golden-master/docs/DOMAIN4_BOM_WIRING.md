# Domain 4 — BOM & Wiring (Mechatronics)

**Artifacts:** `The_Spinny_Head_Stabilizer`, `Hyper_Torque_Actuator_V9`, `The_UFW_Victory_Monolith`  
**Host:** M5Stack CoreS3 (BMI270 + Port A Wire1 + M-Bus PWM)  
**Incremental BOM:** ~$89.10 (gimbal-only ~$36.45; actuator-only ~$43.15)

## Safety

- Never power MG996R/DS3218 servos from CoreS3 USB 5V — use the dedicated 6.0 V buck rail.
- 10 kΩ pull-downs on DRV8871 IN1/IN2 so the motor coasts during ESP32 reset/flash.
- 3 A PPTC + SMBJ15A on the 12 V bus for regenerative reverse spikes.
- Single-point star ground: 12 V PSU−, buck GND, DRV8871 GND, CoreS3 GND, copper-foil tab.

## Bill of Materials

| Ref | Component | Qty | Est. | Source |
|-----|-----------|-----|------|--------|
| U1 | M5Stack CoreS3 | 1 | *(reused)* | M5Stack |
| U2 | Adafruit DRV8871 | 1 | $7.50 | Adafruit / DigiKey |
| U3 | AS5600 + N52 magnet | 1 | $4.50 | DigiKey |
| U4 | INA226 + MCP1700-3302E | 1 set | $4.15 | DigiKey |
| U5 | Pololu D24V22F6 6.0 V buck | 1 | $8.95 | Pololu |
| M1 | 12 V 37GB-520 gearmotor | 1 | $14.50 | Pololu / Amazon |
| M2–M3 | DS3218 / MG996R servos | 2 | $8.50 ea | Amazon |
| P1 | 12 V 3 A PSU | 1 | $12.50 | Amazon |
| PROT | PPTC, TVS, caps, resistors | 1 kit | $6.00 | DigiKey |
| CAD | PETG + copper tape + inserts + magnets | 1 kit | $14.00 | Amazon |

## Pin Matrix

| From | To | Rail / Signal | AWG | Rule |
|------|-----|---------------|-----|------|
| 12 V PSU + | PPTC → 470 µF + SMBJ15A → INA226 → DRV8871 VM & buck VIN | 12 V motor | 18 | Clamp regenerative spikes |
| 6 V buck VOUT | 220 µF → Pitch/Roll servo VCC | 6 V servo | 20 | Isolated from USB 5V |
| Port A 5V | MCP1700 → AS5600 & INA226 VCC | 3.3 V I2C | 24 | Pull-ups at 3.3 V only |
| Port A G2/G1 | AS5600 `0x36`, INA226 `0x40` | Wire1 400 kHz | 26 | Isolated from Wire0 IMU |
| M-Bus G5/G6 | 330 Ω → Pitch/Roll SIG | 50 Hz LEDC | 26 | Series limit on power-up |
| M-Bus G7/G8 | DRV8871 IN1/IN2 (+10 kΩ PD) | 20 kHz LEDC | 26 | Safe boot / coast-stop |

## Firmware CLI

```
MODE GIMBAL | MODE TORQUE | TARGET <0-360> | STOP
```

Flash: `cd firmware/m5_utah_domain4_mechatronics && pio run -e m5stack-cores3 -t upload`

## CAD

Parametric OpenSCAD: [`../hardware_cad/ufw_victory_monolith.scad`](../hardware_cad/ufw_victory_monolith.scad)  
Set `render_part` to `"bay"`, `"top_bezel"`, `"cycloid_rotor"`, or `"all"`.
