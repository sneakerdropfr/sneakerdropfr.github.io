#!/usr/bin/env python3
"""
SneakerDrop FR — Click Tracker
FastAPI + SQLite server-side click tracking for retailer links.

Endpoints:
  POST /click          — record a click event
  POST /pageview       — record a page view
  GET  /stats          — JSON stats (mot de passe dans X-Admin-Token)
  GET  /admin          — HTML dashboard
  GET  /health         — liveness check

Usage:
  pip install fastapi uvicorn
  python click_tracker.py

Default port: 8421
"""

import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

# ── Config ─────────────────────────────────────────────────────────────────────
PORT        = int(os.getenv("TRACKER_PORT", 8421))
DB_PATH     = Path(os.getenv("TRACKER_DB", "/var/data/clicks.db"))
SITE_ORIGIN = os.getenv("SITE_ORIGIN", "https://sneakerdropfr.fr")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")   # vide = tableau de bord fermé
HOST        = os.getenv("TRACKER_HOST", "127.0.0.1")   # nginx seulement, pas d'accès direct depuis Internet

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# ── DB helpers ─────────────────────────────────────────────────────────────────
def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS clicks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                ts          TEXT    NOT NULL,          -- ISO 8601 UTC
                release_id  TEXT    NOT NULL,          -- e.g. air-jordan-3-retro-true-blue
                retailer    TEXT    NOT NULL,          -- e.g. BSTN, GOAT, Nike
                url         TEXT    NOT NULL,
                is_resell   INTEGER NOT NULL DEFAULT 0,
                is_raffle   INTEGER NOT NULL DEFAULT 0,
                referrer    TEXT,
                ua          TEXT
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS idx_ts         ON clicks(ts)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_release    ON clicks(release_id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_retailer   ON clicks(retailer)")
        db.execute("""
            CREATE TABLE IF NOT EXISTS pageviews (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                ts       TEXT NOT NULL,
                page     TEXT NOT NULL,
                referrer TEXT,
                ua       TEXT
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS idx_pv_ts   ON pageviews(ts)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_pv_page ON pageviews(page)")
        db.commit()

# ── Lifespan ───────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="SneakerDrop FR Click Tracker", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

ORIGINES = [SITE_ORIGIN, SITE_ORIGIN.replace("https://", "https://www.")]
MAGASINS = {"104979": "BSTN", "20964": "Solebox", "122628": "Snipes", "121522": "Reebok", "86255": "Salomon"}
ROBOTS = re.compile(r"bot|crawl|spider|headless|python|curl|wget|scrapy|lighthouse", re.I)
_passages: dict = {}      # adresse -> [minute, nombre], en mémoire seulement, jamais enregistré


def trop(request: Request) -> bool:
    """Plus de 60 envois par minute et par visiteur (600 si nginx ne transmet pas l'adresse)."""
    ip = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    minute = int(time.time() // 60)
    if len(_passages) > 5000:
        _passages.clear()
    p = _passages.setdefault(ip or "-", [minute, 0])
    if p[0] != minute:
        p[0], p[1] = minute, 0
    p[1] += 1
    return p[1] > (60 if ip else 600)


async def lire(request: Request):
    """(données, None) ou (None, réponse d'erreur). Seules les pages du site peuvent envoyer."""
    if request.headers.get("origin") not in ORIGINES:
        return None, JSONResponse({"ok": False, "error": "origin"}, status_code=403)
    if trop(request):
        return None, JSONResponse({"ok": False, "error": "too many requests"}, status_code=429)
    try:
        taille = int(request.headers.get("content-length") or 0)
    except ValueError:
        taille = 10 ** 9
    if taille > 4096:
        return None, JSONResponse({"ok": False, "error": "too large"}, status_code=413)
    try:
        body = await request.json()
    except Exception:
        body = None
    if not isinstance(body, dict):
        return None, JSONResponse({"ok": False, "error": "invalid JSON"}, status_code=400)
    return body, None


def magasin(nom: str, url: str) -> str:
    """Nom propre : sans la liste des tailles, et retrouvé depuis le lien quand la page ne le donne pas."""
    nom = re.split(r"\s*(?:Tailles? |De retour|Voir sur|Aucune taille)", nom)[0].strip()
    if nom and nom not in ("buy_btn", "unknown"):
        return nom
    try:
        u = urlsplit(url); q = parse_qs(u.query); hote = (u.hostname or "").replace("www.", "", 1)
    except ValueError:
        return "inconnu"
    if hote == "awin1.com":
        return MAGASINS.get((q.get("awinmid") or q.get("m") or [""])[0], "Awin (autre)")
    return hote or "inconnu"


def autorise(request: Request) -> bool:
    """Mot de passe dans l'en-tête. Dans l'adresse, il n'est accepté que pour un script du serveur lui-même (pas via nginx)."""
    jeton = request.headers.get("x-admin-token") or ""
    if not jeton and not request.headers.get("x-real-ip") and not request.headers.get("x-forwarded-for") and request.client and request.client.host == "127.0.0.1" \
            and request.headers.get("host", "").split(":")[0] in ("127.0.0.1", "localhost"):
        jeton = request.query_params.get("token") or ""
    return bool(ADMIN_TOKEN) and hmac.compare_digest(jeton.encode(), ADMIN_TOKEN.encode())


app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINES,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["Content-Type"],
)

# ── POST /click ────────────────────────────────────────────────────────────────
@app.post("/click")
async def record_click(request: Request):
    body, refus = await lire(request)
    if refus:
        return refus

    release_id = str(body.get("release_id", "")).strip()[:120]
    retailer   = str(body.get("retailer",   "")).strip()[:80]
    url        = str(body.get("url",        "")).strip()[:500]
    is_resell  = int(bool(body.get("is_resell", False)))
    is_raffle  = int(bool(body.get("is_raffle", False)))

    if not retailer or not re.fullmatch(r"[\w.:/%+-]+", release_id) or not re.match(r"https?://[^\s<>\"']+$", url):
        return JSONResponse({"ok": False, "error": "invalid fields"}, status_code=422)
    retailer = re.sub(r"[<>\"'`\x00-\x1f]", "", magasin(retailer, url))[:80] or "inconnu"

    ts       = datetime.now(timezone.utc).isoformat()
    referrer = str(request.headers.get("referer", ""))[:200]
    ua       = str(request.headers.get("user-agent", ""))[:200]

    if ROBOTS.search(ua):
        return JSONResponse({"ok": True})      # robot : pas compté

    with get_db() as db:
        db.execute(
            "INSERT INTO clicks (ts, release_id, retailer, url, is_resell, is_raffle, referrer, ua) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ts, release_id, retailer, url, is_resell, is_raffle, referrer, ua),
        )
        db.commit()

    return JSONResponse({"ok": True})

# ── GET /stats ─────────────────────────────────────────────────────────────────
@app.get("/stats")
async def get_stats(request: Request, days: int = 30):
    if trop(request):
        return JSONResponse({"error": "too many requests"}, status_code=429)
    if not autorise(request):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    days = max(1, min(days, 400))

    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    with get_db() as db:
        total = db.execute(
            "SELECT COUNT(*) FROM clicks WHERE ts >= ?", (since,)
        ).fetchone()[0]

        top_releases = db.execute(
            "SELECT release_id, COUNT(*) as cnt FROM clicks WHERE ts >= ? "
            "GROUP BY release_id ORDER BY cnt DESC LIMIT 20",
            (since,),
        ).fetchall()

        par_magasin: dict = {}
        for x in db.execute("SELECT retailer, url, COUNT(*) as cnt FROM clicks WHERE ts >= ? GROUP BY retailer, url", (since,)):
            nom = magasin(x["retailer"], x["url"])
            par_magasin[nom] = par_magasin.get(nom, 0) + x["cnt"]
        top_retailers = [{"retailer": n, "cnt": c} for n, c in sorted(par_magasin.items(), key=lambda z: -z[1])[:20]]

        by_day = db.execute(
            "SELECT substr(ts,1,10) as day, COUNT(*) as cnt FROM clicks WHERE ts >= ? "
            "GROUP BY day ORDER BY day DESC LIMIT 30",
            (since,),
        ).fetchall()

        by_type = db.execute(
            "SELECT "
            "  SUM(CASE WHEN is_resell=0 AND is_raffle=0 THEN 1 ELSE 0 END) as retail, "
            "  SUM(is_resell) as resell, "
            "  SUM(is_raffle) as raffle "
            "FROM clicks WHERE ts >= ?",
            (since,),
        ).fetchone()

        total_pv = db.execute(
            "SELECT COUNT(*) FROM pageviews WHERE ts >= ?", (since,)
        ).fetchone()[0]
        top_pages = db.execute(
            "SELECT page, COUNT(*) as cnt FROM pageviews WHERE ts >= ? "
            "GROUP BY page ORDER BY cnt DESC LIMIT 20", (since,)
        ).fetchall()
        pv_by_day = db.execute(
            "SELECT substr(ts,1,10) as day, COUNT(*) as cnt FROM pageviews WHERE ts >= ? "
            "GROUP BY day ORDER BY day DESC LIMIT 30", (since,)
        ).fetchall()
    return JSONResponse({
        "period_days": days,
        "total_clicks": total,
        "total_pageviews": total_pv,
        "top_pages": [dict(r) for r in top_pages],
        "pv_by_day": [dict(r) for r in pv_by_day],
        "by_type": {
            "retail": by_type["retail"] or 0,
            "resell": by_type["resell"] or 0,
            "raffle": by_type["raffle"] or 0,
        },
        "top_releases":  [dict(r) for r in top_releases],
        "top_retailers": top_retailers,
        "by_day":        [dict(r) for r in by_day],
    }, headers={"Cache-Control": "no-store"})

# ── GET /health ────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}

# ── GET /admin ─────────────────────────────────────────────────────────────────
ADMIN_HTML = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SneakerDrop FR — Clics Retailers</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  :root{--r:#FF2D2D;--bg:#0A0A0A;--card:#141414;--border:#222;--txt:#fff;--muted:#888}
  body{background:var(--bg);color:var(--txt);font-family:'Segoe UI',system-ui,sans-serif;padding:2rem}
  h1{font-size:1.4rem;font-weight:900;letter-spacing:.05em;margin-bottom:.3rem}
  h1 span{color:var(--r)}
  .sub{color:var(--muted);font-size:.85rem;margin-bottom:2rem}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:1rem;margin-bottom:2rem}
  .kpi{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:1.2rem 1.5rem}
  .kpi__val{font-size:2rem;font-weight:900;line-height:1}
  .kpi__lbl{color:var(--muted);font-size:.75rem;text-transform:uppercase;letter-spacing:.07em;margin-top:.3rem}
  .kpi--accent .kpi__val{color:var(--r)}
  section{margin-bottom:2.5rem}
  h2{font-size:1rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;margin-bottom:1rem;color:var(--muted)}
  table{width:100%;border-collapse:collapse}
  th{text-align:left;font-size:.7rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:.5rem .75rem;border-bottom:1px solid var(--border)}
  td{padding:.6rem .75rem;border-bottom:1px solid var(--border);font-size:.9rem}
  tr:last-child td{border-bottom:none}
  .bar-wrap{background:#1e1e1e;border-radius:4px;height:6px;margin-top:.3rem;overflow:hidden}
  .bar{background:var(--r);height:100%;border-radius:4px;transition:width .4s}
  .badge{display:inline-block;padding:.15rem .5rem;border-radius:999px;font-size:.65rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase}
  .badge-retail{background:#0d3320;color:#4ade80}
  .badge-resell{background:#3d0e0e;color:#f87171}
  .badge-raffle{background:#2d2200;color:#fbbf24}
  .chart{display:flex;align-items:flex-end;gap:3px;height:80px;margin-top:.5rem}
  .chart-bar{flex:1;background:var(--r);border-radius:3px 3px 0 0;min-height:2px;position:relative;cursor:default}
  .chart-bar:hover::after{content:attr(data-tip);position:absolute;bottom:110%;left:50%;transform:translateX(-50%);background:#222;color:#fff;font-size:.65rem;padding:.2rem .45rem;border-radius:4px;white-space:nowrap}
  select{background:#1a1a1a;color:#fff;border:1px solid var(--border);border-radius:6px;padding:.4rem .75rem;font-size:.85rem;margin-bottom:1rem}
  .loading{color:var(--muted);font-size:.9rem;padding:2rem 0;text-align:center}
</style>
</head>
<body>
<h1>SneakerDrop <span>FR</span> — Clics Retailers</h1>
<p class="sub" id="updated">Chargement…</p>
<form id="acces" hidden style="margin-bottom:1.5rem"><input id="mdp" type="password" autocomplete="current-password" placeholder="Mot de passe" style="padding:.5rem .75rem;border-radius:6px;border:1px solid #333;background:#1a1a1a;color:#fff"> <button style="padding:.5rem 1rem;border-radius:6px;border:0;background:#FF2D2D;color:#fff;font-weight:700">Ouvrir</button></form>

<select id="period">
  <option value="7">7 derniers jours</option>
  <option value="30" selected>30 derniers jours</option>
  <option value="90">90 derniers jours</option>
</select>

<div class="grid" id="kpis"><div class="loading">Chargement…</div></div>

<section>
  <h2>Clics par jour</h2>
  <div class="chart" id="chart"></div>
</section>

<section>
  <h2>Top paires</h2>
  <table><thead><tr><th>#</th><th>Release</th><th>Clics</th><th></th></tr></thead>
  <tbody id="tbl-releases"></tbody></table>
</section>

<section>
  <h2>Top retailers</h2>
  <table><thead><tr><th>#</th><th>Retailer</th><th>Clics</th><th></th></tr></thead>
  <tbody id="tbl-retailers"></tbody></table>
</section>
<section>
  <h2>Top pages vues</h2>
  <table><thead><tr><th>#</th><th>Page</th><th>Vues</th><th></th></tr></thead>
  <tbody id="tbl-pages"></tbody></table>
</section>

<script nonce="__NONCE__">
// Le mot de passe reste dans cet onglet et part dans un en-tête, jamais dans l'adresse
let TOKEN = new URLSearchParams(location.search).get('token') || sessionStorage.getItem('jeton') || '';
if (location.search) history.replaceState(null, '', location.pathname);
const esc = v => String(v ?? '').replace(/[&<>"'`]/g, c => '&#' + c.charCodeAt(0) + ';');
const lien = id => id.startsWith('page:') ? id.slice(5) : '/sorties/' + id + '.html';

async function load() {
  const days = document.getElementById('period').value;
  const acces = document.getElementById('acces'), info = document.getElementById('updated');
  if (!TOKEN) { acces.hidden = false; info.textContent = 'Entre le mot de passe du tableau de bord.'; return; }
  let res;
  try { res = await fetch(`/stats?days=${days}`, {headers: {'X-Admin-Token': TOKEN}}); } catch (e) { info.textContent = 'Compteur injoignable.'; return; }
  if (res.status === 401) { TOKEN = ''; sessionStorage.removeItem('jeton'); acces.hidden = false; info.textContent = 'Mot de passe refusé.'; return; }
  if (!res.ok) { info.textContent = 'Erreur ' + res.status + ', réessaie dans une minute.'; return; }
  acces.hidden = true; sessionStorage.setItem('jeton', TOKEN);
  const d = await res.json();

  document.getElementById('updated').textContent =
    `Mis à jour : ${new Date().toLocaleTimeString('fr-FR')} — période : ${days} jours`;

  // KPIs
  const total = d.total_clicks, une = d.top_releases.find(r => !r.release_id.startsWith('page:'));
  document.getElementById('kpis').innerHTML = `
    <div class="kpi kpi--accent"><div class="kpi__val">${total}</div><div class="kpi__lbl">Clics totaux</div></div>
    <div class="kpi"><div class="kpi__val">${d.by_type.retail}</div><div class="kpi__lbl">Retail</div></div>
    <div class="kpi"><div class="kpi__val">${d.by_type.resell}</div><div class="kpi__lbl">Resell</div></div>
    <div class="kpi"><div class="kpi__val">${d.by_type.raffle}</div><div class="kpi__lbl">Raffle</div></div>
    <div class="kpi"><div class="kpi__val" style="font-size:1.05rem;line-height:1.3">${une ? esc(une.release_id.split('-').slice(0,4).join(' ')) : '—'}</div><div class="kpi__lbl">#1 paire</div></div>
    <div class="kpi kpi--green"><div class="kpi__val">${d.total_pageviews || 0}</div><div class="kpi__lbl">Pages vues</div></div>
  `;

  // Chart
  const byDay = [...d.by_day].reverse();
  const maxVal = Math.max(...byDay.map(x => x.cnt), 1);
  document.getElementById('chart').innerHTML = byDay.map(x => {
    const h = Math.round((x.cnt / maxVal) * 100);
    return `<div class="chart-bar" style="height:${h}%" data-tip="${esc(x.day)}: ${x.cnt} clics"></div>`;
  }).join('');

  // Top releases
  const maxR = d.top_releases[0]?.cnt || 1;
  document.getElementById('tbl-releases').innerHTML = d.top_releases.map((r, i) => `
    <tr>
      <td style="color:var(--muted)">${i+1}</td>
      <td><a href="https://sneakerdropfr.fr${esc(lien(r.release_id))}" target="_blank" rel="noopener"
           style="color:#fff;text-decoration:none">${esc(r.release_id)}</a></td>
      <td><strong>${r.cnt}</strong></td>
      <td style="width:120px"><div class="bar-wrap"><div class="bar" style="width:${Math.round(r.cnt/maxR*100)}%"></div></div></td>
    </tr>`).join('');

  // Top retailers
  const maxRt = d.top_retailers[0]?.cnt || 1;
  document.getElementById('tbl-retailers').innerHTML = d.top_retailers.map((r, i) => `
    <tr>
      <td style="color:var(--muted)">${i+1}</td>
      <td>${esc(r.retailer)}</td>
      <td><strong>${r.cnt}</strong></td>
      <td style="width:120px"><div class="bar-wrap"><div class="bar" style="width:${Math.round(r.cnt/maxRt*100)}%"></div></div></td>
    </tr>`).join('');
  // Top pages
  const pages = d.top_pages || [];
  const maxPv = pages[0]?.cnt || 1;
  document.getElementById('tbl-pages').innerHTML = pages.length ? pages.map((r, i) => `
    <tr>
      <td style="color:var(--muted)">${i+1}</td>
      <td><a href="https://sneakerdropfr.fr${esc(r.page)}" target="_blank" rel="noopener" style="color:#fff;text-decoration:none">${esc(r.page)}</a></td>
      <td><strong>${r.cnt}</strong></td>
      <td style="width:120px"><div class="bar-wrap"><div class="bar" style="width:${Math.round(r.cnt/maxPv*100)}%"></div></div></td>
    </tr>`).join('') : '<tr><td colspan="4" style="color:var(--muted);text-align:center">Aucune donnée</td></tr>';
}

document.getElementById('period').addEventListener('change', load);
document.getElementById('acces').addEventListener('submit', e => { e.preventDefault(); TOKEN = document.getElementById('mdp').value.trim(); document.getElementById('mdp').value = ''; load(); });
load();
setInterval(() => { if (TOKEN) load(); }, 60000); // refresh auto toutes les 60s
</script>
</body>
</html>
"""

@app.get("/admin", response_class=HTMLResponse)
async def admin(request: Request):
    # La page ne contient aucune donnée : les chiffres viennent de /stats, qui demande le mot de passe
    nonce = secrets.token_urlsafe(16)
    return HTMLResponse(ADMIN_HTML.replace("__NONCE__", nonce), headers={
        "Content-Security-Policy": f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex"})

# ── POST /pageview ─────────────────────────────────────────────────────────────
@app.post("/pageview")
async def record_pageview(request: Request):
    body, refus = await lire(request)
    if refus:
        return refus
    page = str(body.get("page", "")).strip()[:200]
    if not re.fullmatch(r"/[\w.:/%+-]*", page):
        return JSONResponse({"ok": False, "error": "invalid page"}, status_code=422)
    ts       = datetime.now(timezone.utc).isoformat()
    referrer = str(request.headers.get("referer", ""))[:200]
    ua       = str(request.headers.get("user-agent", ""))[:200]
    if ROBOTS.search(ua):
        return JSONResponse({"ok": True})      # robot : pas compté

    with get_db() as db:
        db.execute(
            "INSERT INTO pageviews (ts, page, referrer, ua) VALUES (?,?,?,?)",
            (ts, page, referrer, ua)
        )
        db.commit()
    return JSONResponse({"ok": True})

# ── Entrypoint ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT, access_log=False)
