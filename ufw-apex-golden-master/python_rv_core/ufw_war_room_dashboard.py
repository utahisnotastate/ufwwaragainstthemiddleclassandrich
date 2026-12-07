#!/usr/bin/env python3
"""
UFW APEX GOLDEN MASTER — AIR-GAPPED WAR-ROOM COMMAND CENTER (Zero Cloud / Zero CDN)
Run from python_rv_core/:
  uvicorn ufw_war_room_dashboard:app --host 127.0.0.1 --port 8023
Or from monorepo root:
  py -3 -m uvicorn python_rv_core.ufw_war_room_dashboard:app --host 127.0.0.1 --port 8023
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# Allow `from domain5_command_suite import ...` when launched via uvicorn module path
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from domain5_command_suite import compile_foia_packet, init_taxonomy_fts5  # noqa: E402

DB_PATH = os.environ.get("UFW_MASTER_DB", str(_HERE.parent / "ufw_apex_master.sqlite"))
app = FastAPI(title="UFW Apex Golden Master War Room")
init_taxonomy_fts5(DB_PATH).close()


class FoiaReq(BaseModel):
    agency: str = "Department of Energy"
    topic: str = "Open-Source Energy Harvesting Standards"


@app.get("/api/taxonomy/search")
def search_taxonomy(q: str = "Tellegen OR Calderon OR Crystal"):
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT artifact, domain, tier, summary FROM master_index "
            "WHERE master_index MATCH ? LIMIT 20",
            (q,),
        ).fetchall()
        return {
            "results": [
                {"artifact": r[0], "domain": r[1], "tier": r[2], "summary": r[3]} for r in rows
            ]
        }
    except sqlite3.OperationalError as exc:
        return {"results": [], "error": str(exc)}
    finally:
        conn.close()


@app.post("/api/foia/generate")
def generate_foia(req: FoiaReq):
    return {"markdown": compile_foia_packet(req.agency, req.topic)}


@app.get("/api/health")
def health():
    return {"ok": True, "db": DB_PATH, "service": "ufw-apex-war-room"}


HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>UFW APEX GOLDEN MASTER // WAR ROOM</title>
<style>
  :root { --bg:#0a0e12; --card:#121920; --line:#1f2d38; --fg:#dce8f0; --acc:#2ee6a6; --dim:#7d94a5; }
  * { box-sizing:border-box; font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  body { margin:0; padding:18px; background:var(--bg); color:var(--fg); }
  h1 { margin:0 0 14px; font-size:18px; color:var(--acc); border-bottom:1px solid var(--line); padding-bottom:8px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:14px; }
  .panel { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:14px; }
  input, button { background:#080b0e; color:var(--fg); border:1px solid var(--line); padding:7px 10px; border-radius:4px; }
  button { background:var(--acc); color:#07120e; font-weight:700; cursor:pointer; }
  pre { background:#080b0e; padding:10px; border-radius:4px; overflow:auto; font-size:12px; border:1px solid var(--line); }
  #pacer-ring { width:72px; height:72px; border-radius:50%; margin:12px auto; background:radial-gradient(circle, #2ee6a6, #0d3b2c); transition:transform 0.1s linear; }
</style>
</head>
<body>
<h1>UFW APEX GOLDEN MASTER // 24-ARTIFACT LOCAL COMMAND CENTER (ZERO CLOUD)</h1>
<div class="grid">
  <div class="panel">
    <div style="color:var(--dim);font-size:12px;margin-bottom:8px;">LIVING IMAGINATION TAXONOMY (SQLite FTS5)</div>
    <input id="q" value="Calderon OR Tellegen OR Crystal" style="width:72%"/>
    <button onclick="doSearch()">SEARCH</button>
    <pre id="tax-out">Click SEARCH to query local FTS5 vault...</pre>
  </div>
  <div class="panel">
    <div style="color:var(--dim);font-size:12px;margin-bottom:8px;">BUREAUCRACY BYPASS PROTOCOL (OFFLINE FOIA COMPILER)</div>
    <input id="ag" value="NSF" style="width:35%"/>
    <input id="tp" value="Open Hardware Grants" style="width:42%"/>
    <button onclick="doFoia()">BUILD</button>
    <pre id="foia-out">Ready.</pre>
  </div>
  <div class="panel" style="text-align:center;">
    <div style="color:var(--dim);font-size:12px;">THE EMPATHY PATCH (0.10 Hz COHERENCE PACER)</div>
    <div id="pacer-ring"></div>
    <div id="pacer-lbl" style="font-size:15px;font-weight:700;color:var(--acc);">INHALE</div>
  </div>
</div>
<script>
async function doSearch() {
  const r = await fetch('/api/taxonomy/search?q=' + encodeURIComponent(document.getElementById('q').value));
  document.getElementById('tax-out').textContent = JSON.stringify(await r.json(), null, 2);
}
async function doFoia() {
  const r = await fetch('/api/foia/generate', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({agency: document.getElementById('ag').value, topic: document.getElementById('tp').value})
  });
  document.getElementById('foia-out').textContent = (await r.json()).markdown;
}
setInterval(() => {
  const ph = ((Date.now() / 1000) % 10.0) / 10.0;
  const s = 0.65 + 0.65 * 0.5 * (1.0 - Math.cos(2.0 * Math.PI * ph));
  document.getElementById('pacer-ring').style.transform = `scale(${s.toFixed(3)})`;
  document.getElementById('pacer-lbl').textContent = ph < 0.45 ? 'INHALE (4.5s)' : 'EXHALE (5.5s)';
}, 80);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_UI
