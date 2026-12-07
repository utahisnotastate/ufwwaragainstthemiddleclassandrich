# Domain 5 — BOM & Wiring (Command Suite)

**Artifacts:** Oculus, Tactical Command Table, Panopticon, Baby Sophie, Utah_1 Thought, Living Imagination Taxonomy, Bureaucracy Bypass, Empathy Patch  
**Hosts:** 1× CoreS3 (Node 0) + 3× AtomS3 Lite (Nodes 1–3)  
**Incremental BOM:** ~$34.40 (software-only Basic tier: $0)

## Safety

- DRV2605L on Port A Wire1 at **3.3 V only** (never raw 5 V).
- Per-node USB power via 500 mA PPTC — avoid daisy-chaining 5 V across room-scale mesh.
- Empathy pacer RGB capped ≤25% brightness in firmware intent (<15 mA).
- War Room FastAPI binds **127.0.0.1 only** — air-gapped by default.

## Bill of Materials

| Ref | Component | Qty | Est. | Source |
|-----|-----------|-----|------|--------|
| N0 | M5Stack CoreS3 | 1 | *(reused)* | M5Stack |
| N1–N3 | AtomS3 Lite | 3 | $7.50 ea | M5Stack |
| U1 | Adafruit DRV2605L + LRA | 1 | $9.95 | Adafruit |
| F1–F3 | 500 mA PPTC + bypass caps | 3 sets | $0.65 | DigiKey |

## Pin / Power Notes

| Node / Pin | Net | Destination | Note |
|------------|-----|-------------|------|
| CoreS3 G2/G1 | Wire1 I2C | DRV2605L `0x5A` | 3.3 V LDO |
| AtomS3 G35 | RGB_PACER | Onboard WS2812 | Internal |
| AtomS3 USB-C | 5V_IN | PPTC → board | Isolated per node |

## Firmware

```bash
cd firmware/espnow_coherent_cell
pio run -e node0-cores3 -t upload --upload-port COM5
# Update -DNODE_ID=1..3 and RING_MACS[] with each board's boot MAC, then flash AtomS3
```

CLI: `PACER ON` / `PACER OFF`

## Host software

```bash
py -3 python_rv_core/domain5_command_suite.py --tier basic
py -3 python_rv_core/domain5_command_suite.py --tier taxonomy --query "Calderon"
py -3 python_rv_core/domain5_command_suite.py --tier foia --query "Open Hardware"
py -3 -m uvicorn python_rv_core.ufw_war_room_dashboard:app --host 127.0.0.1 --port 8023
```
