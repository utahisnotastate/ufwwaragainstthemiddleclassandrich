# ESP-NOW Coherent Cell (Domain 5)

4-node C₄ ring Fisher consensus mesh + 0.1 Hz Empathy Patch pacer.

| Env | Board | Flag |
|-----|-------|------|
| `node0-cores3` | M5Stack CoreS3 | `-DNODE_ID=0` |
| `node-atoms3` | AtomS3 Lite | `-DNODE_ID=1` (edit 1–3) |

1. Flash each board once; note `mac` from boot JSON.
2. Paste MACs into `RING_MACS` in `src/main.cpp`.
3. Re-flash with correct `NODE_ID`.

Host ingest: `py -3 python_rv_core/domain5_command_suite.py --tier intermediate --port COM5`
