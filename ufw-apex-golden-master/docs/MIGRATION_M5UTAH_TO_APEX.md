# Migration: M5-Utah Flux → Apex Golden Master

| Concern | M5-Utah | Apex Golden Master |
|---------|---------|-------------------|
| Goal | Plug-and-play mode injection | Verified World-A physics + instrumentation |
| Kernel | `M5IntegratedKernel` + `.flux.json` | Domain firmware (`m5_utah_apex_kernel`, domain2, rp2350) |
| Host | `studio.py` / `omni_flash.py` | `python_rv_core/domainN_*.py --tier …` |
| Scope | 6 Flux artifacts | 24-matrix map; Domains 1–3 implemented |
| Verification | Serial ACK + UI | SymPy/SciPy asserts + live SQLite telemetry |

## When to use which

- **Demo / classroom / zero-friction modes** → stay on `M5-Utah/`
- **Bench measurement, BOM builds, academic inverse problems** → use `ufw-apex-golden-master/`
- **Both** → Flash Apex Domain firmware for experiments; keep Flux for quick UI modes

## Shared hardware

CoreS3 Port A/B/C pin conventions are aligned where possible (Wire1 on G2/G1, Port B ADC G8/G9). Domain 1 Apex firmware **replaces** the Lazarus Flux kernel while installed — re-flash `M5-Utah` payloads to return to Flux modes.
