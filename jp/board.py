"""Generate zero-backend static Executive Local Console (dashboard/index.html + v2.json)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from . import DASHBOARD_DIR, STATE_DIR, resolve_persona_dir
from .db import now_local


def load_automation_state() -> dict[str, Any]:
    p = STATE_DIR / "automation.json"
    if not p.exists():
        return {"daemons": [], "last_pulse_at": "", "calendar_slots": [], "highlights": []}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"daemons": [], "last_pulse_at": "", "calendar_slots": [], "highlights": []}


def build_board_data(conn: sqlite3.Connection) -> dict[str, Any]:
    char = json.loads((resolve_persona_dir() / "character.json").read_text(encoding="utf-8"))
    total = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    tier_counts = dict(conn.execute("SELECT tier, COUNT(*) FROM applications GROUP BY tier").fetchall())
    status_counts = dict(conn.execute("SELECT status, COUNT(*) FROM applications GROUP BY status").fetchall())

    priority_rows = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, company, role, platform, city, pay, status, tier, character_score,
                   fit_reasons, applied_at, replied_at, next_action, notes
            FROM applications
            WHERE status IN ('interviewing', 'screening', 'replied', 'scouted', 'offer')
               OR (status = 'submitted' AND tier IN ('S', 'A'))
            ORDER BY
                CASE status
                    WHEN 'offer' THEN 0
                    WHEN 'interviewing' THEN 1
                    WHEN 'screening' THEN 2
                    WHEN 'replied' THEN 3
                    WHEN 'scouted' THEN 4
                    ELSE 5
                END,
                character_score DESC,
                applied_at DESC
            LIMIT 40
            """
        ).fetchall()
    ]

    interviews = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM interviews ORDER BY scheduled_at DESC, id DESC LIMIT 20"
        ).fetchall()
    ]

    archive_index = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, company, role, platform, city, pay, status, tier, character_score, applied_at, replied_at
            FROM applications
            ORDER BY applied_at DESC, updated_at DESC
            """
        ).fetchall()
    ]

    return {
        "generated_at": now_local(),
        "version": "1.0",
        "owner": char.get("owner", "Candidate"),
        "totals": {
            "all": total,
            "s_tier": tier_counts.get("S", 0),
            "a_tier": tier_counts.get("A", 0),
            "replied_or_active": sum(
                status_counts.get(s, 0) for s in ("replied", "screening", "interviewing", "offer")
            ),
            "interviews_logged": len(interviews),
            "weekly_cap": char.get("weekly_interview_cap", 3),
        },
        "tier_counts": tier_counts,
        "status_counts": status_counts,
        "character": {
            "s_signals": char.get("s_tier_signals", [])[:10],
            "a_signals": char.get("a_tier_signals", [])[:10],
            "traps": char.get("trap_signals", [])[:8],
            "salary_target_k": char.get("salary_target_range_k", [20, 30]),
        },
        "priority_funnel": priority_rows,
        "interviews": interviews,
        "automation": load_automation_state(),
        "archive": archive_index,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Job Partner Kit · Local Console</title>
<style>
  :root {
    --bg: #0b0d12; --card: #141821; --card2: #1a1f2c; --border: #262d3d;
    --text: #eef2f9; --muted: #8f9bb3; --accent: #5b9bff; --green: #34d399;
    --amber: #fbbf24; --red: #f87171; --purple: #a78bfa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5; padding: 28px 24px 64px;
  }
  .wrap { max-width: 1180px; margin: 0 auto; }
  header { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
  h1 { font-size: 24px; font-weight: 650; letter-spacing: -0.02em; }
  .sub { color: var(--muted); font-size: 13px; margin-top: 4px; }
  .pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: var(--card2); border: 1px solid var(--border); color: var(--muted); }
  .pill.live { color: var(--green); border-color: rgba(52,211,153,.35); background: rgba(52,211,153,.08); }
  .grid4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 22px; }
  @media (max-width: 820px) { .grid4 { grid-template-columns: repeat(2, 1fr); } }
  .stat { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; }
  .stat .k { color: var(--muted); font-size: 12px; }
  .stat .v { font-size: 26px; font-weight: 700; margin-top: 4px; }
  .stat .d { color: var(--muted); font-size: 12px; margin-top: 4px; }
  .section { background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 20px; margin-bottom: 20px; }
  .sec-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; flex-wrap: wrap; }
  .sec-head h2 { font-size: 16px; font-weight: 650; }
  .radar { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
  @media (max-width: 820px) { .radar { grid-template-columns: 1fr; } }
  .rbox { background: var(--card2); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }
  .rbox h3 { font-size: 13px; margin-bottom: 8px; }
  .tags { display: flex; flex-wrap: wrap; gap: 6px; }
  .tag { font-size: 11px; padding: 3px 8px; border-radius: 6px; background: rgba(255,255,255,.05); color: var(--text); }
  .tag.s { background: rgba(52,211,153,.14); color: var(--green); }
  .tag.a { background: rgba(91,155,255,.15); color: var(--accent); }
  .tag.d { background: rgba(248,113,113,.14); color: var(--red); }
  .tier { display: inline-block; width: 24px; text-align: center; padding: 2px 0; border-radius: 6px; font-weight: 700; font-size: 12px; }
  .tier.S { background: rgba(52,211,153,.18); color: var(--green); }
  .tier.A { background: rgba(91,155,255,.18); color: var(--accent); }
  .tier.B { background: rgba(167,139,250,.18); color: var(--purple); }
  .tier.C { background: rgba(251,191,36,.15); color: var(--amber); }
  .tier.D { background: rgba(248,113,113,.15); color: var(--red); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th { text-align: left; color: var(--muted); font-weight: 500; padding: 8px 10px; border-bottom: 1px solid var(--border); }
  td { padding: 10px; border-bottom: 1px solid rgba(38,45,61,.6); vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  .co { font-weight: 600; }
  .muted { color: var(--muted); font-size: 12px; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; background: var(--card2); color: var(--muted); }
  .badge.interviewing { background: rgba(52,211,153,.16); color: var(--green); }
  .badge.replied, .badge.screening { background: rgba(91,155,255,.16); color: var(--accent); }
  .iv-card { background: var(--card2); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 10px; }
  .iv-top { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
  input.search {
    background: var(--card2); border: 1px solid var(--border); color: var(--text);
    border-radius: 10px; padding: 8px 12px; font-size: 13px; width: 280px; outline: none;
  }
  input.search:focus { border-color: var(--accent); }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Job Partner Kit · Local Console</h1>
      <div class="sub">Character-First Agent Pipeline · SQLite SSOT · Updated <span id="genAt">-</span></div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;">
      <span class="pill live">● Character Scorer</span>
      <span class="pill">Zero-Backend HTML</span>
    </div>
  </header>

  <div class="grid4" id="stats"></div>

  <div class="section">
    <div class="sec-head">
      <h2>Character Radar</h2>
      <span class="muted">Loaded from persona/character.json</span>
    </div>
    <div class="radar" id="radar"></div>
  </div>

  <div class="section">
    <div class="sec-head">
      <h2>Interviews &amp; Reviews</h2>
      <span class="muted">Compatible with MeetingRecorder Pro CLI for post-call audio review</span>
    </div>
    <div id="interviews"></div>
  </div>

  <div class="section">
    <div class="sec-head">
      <h2>Priority Funnel (Active &amp; S/A Tier)</h2>
      <span class="muted">Sorted by stage &amp; Character Score</span>
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>Score</th><th>Company / Role</th><th>Location · Pay</th><th>Status</th><th>Fit Reasons / Next Action</th></tr></thead>
        <tbody id="funnel"></tbody>
      </table>
    </div>
  </div>

  <div class="section">
    <div class="sec-head">
      <h2>Deduplication Archive</h2>
      <input class="search" id="q" placeholder="Filter by company, role, city, or platform..." />
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>Tier</th><th>Company</th><th>Role</th><th>Platform · Date</th><th>Status</th></tr></thead>
        <tbody id="archive"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const DATA = __DATA_JSON__;
const esc = s => String(s || '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
document.getElementById('genAt').textContent = DATA.generated_at;

document.getElementById('stats').innerHTML = [
  ['S-Tier Home Field', DATA.totals.s_tier, 'Highest priority matches'],
  ['A-Tier Strong Fit', DATA.totals.a_tier, 'Worth active outreach'],
  ['Interviews Logged', DATA.totals.interviews_logged, `Weekly cap: ${DATA.totals.weekly_cap}`],
  ['Dedup Pool', DATA.totals.all, 'SQLite instant company lookup'],
].map(([k,v,d]) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`).join('');

document.getElementById('radar').innerHTML = `
  <div class="rbox"><h3 style="color:var(--green)">S-Tier Signals</h3><div class="tags">${DATA.character.s_signals.map(t=>`<span class="tag s">${esc(t)}</span>`).join('')}</div></div>
  <div class="rbox"><h3 style="color:var(--accent)">A-Tier Signals</h3><div class="tags">${DATA.character.a_signals.map(t=>`<span class="tag a">${esc(t)}</span>`).join('')}</div></div>
  <div class="rbox"><h3 style="color:var(--red)">Trap Signals</h3><div class="tags">${DATA.character.traps.map(t=>`<span class="tag d">${esc(t)}</span>`).join('')}</div></div>
`;

document.getElementById('interviews').innerHTML = DATA.interviews.length ? DATA.interviews.map(iv => `
  <div class="iv-card">
    <div class="iv-top">
      <div><strong>${esc(iv.company)}</strong> · ${esc(iv.round)} <span class="muted">(${esc(iv.interviewer || 'TBD')})</span></div>
      <div style="display:flex;gap:8px;align-items:center;">
        <span class="muted">${esc(iv.scheduled_at)}</span>
        <span class="badge ${esc(iv.status)}">${esc(iv.status)}</span>
        ${iv.review_score ? `<span class="pill">${iv.review_score}/10</span>` : ''}
      </div>
    </div>
    <div class="muted" style="margin-top:6px;">${esc(iv.role)} ${iv.recording_id ? `· Recording: <code>${esc(iv.recording_id.slice(0,8))}</code>` : ''}</div>
    ${iv.review_summary ? `<div style="font-size:13px;margin-top:6px;">${esc(iv.review_summary)}</div>` : ''}
  </div>
`).join('') : '<div class="muted">No interviews logged yet.</div>';

document.getElementById('funnel').innerHTML = DATA.priority_funnel.map(r => `
  <tr>
    <td><span class="tier ${esc(r.tier)}">${esc(r.tier)}</span> <span class="muted">${r.character_score}</span></td>
    <td><div class="co">${esc(r.company)}</div><div class="muted">${esc(r.role)}</div></td>
    <td><div>${esc(r.city || '-')}</div><div class="muted">${esc(r.pay || '-')}</div></td>
    <td><span class="badge ${esc(r.status)}">${esc(r.status)}</span><div class="muted">${esc(r.applied_at)}</div></td>
    <td><div style="font-size:12px;">${esc(r.next_action || r.fit_reasons || '-')}</div></td>
  </tr>
`).join('');

function renderArchive(q) {
  const ql = (q || '').trim().toLowerCase();
  const list = ql
    ? DATA.archive.filter(r => `${r.company} ${r.role} ${r.city} ${r.platform}`.toLowerCase().includes(ql)).slice(0, 60)
    : DATA.archive.slice(0, 25);
  document.getElementById('archive').innerHTML = list.map(r => `
    <tr>
      <td><span class="tier ${esc(r.tier)}">${esc(r.tier)}</span> <span class="muted">${r.character_score}</span></td>
      <td class="co">${esc(r.company)}</td>
      <td>${esc(r.role)}</td>
      <td class="muted">${esc(r.platform)} · ${esc(r.applied_at)}</td>
      <td><span class="badge ${esc(r.status)}">${esc(r.status)}</span></td>
    </tr>
  `).join('');
}
renderArchive('');
document.getElementById('q').addEventListener('input', e => renderArchive(e.target.value));
</script>
</body>
</html>
"""


def generate_board(conn: sqlite3.Connection, out_dir: Path = DASHBOARD_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    data = build_board_data(conn)
    (out_dir / "v2.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    html = HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False))
    out = out_dir / "index.html"
    out.write_text(html, encoding="utf-8")
    return out
