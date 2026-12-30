#!/usr/bin/env python3
"""Liens HTML internes pour le référencement (lancé au déploiement GitHub Pages, avant la construction).

- Ajoute un bloc de vrais liens vers les fiches /sorties/ dans index.html, sorties.html et categories/*.html
  (entre <!-- SEO-LINKS:START --> et <!-- SEO-LINKS:END -->, remplacé à chaque passage).
- Crée toutes-les-sorties.html : calendrier complet, sorties à venir puis passées, avec un lien vers chaque fiche.
- Ajoute toutes-les-sorties.html au sitemap.xml s'il n'y est pas.
Ne touche qu'aux fichiers du dossier de travail du déploiement : rien n'est commité.
"""
import json, os, re, sys
from datetime import date
from html import escape

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
SITE = "https://sneakerdropfr.fr"
ARCHIVE = "toutes-les-sorties.html"
COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
START, END = "<!-- SEO-LINKS:START -->", "<!-- SEO-LINKS:END -->"
JORDAN = {"air jordan", "jordan", "jordan brand"}
CATS = {
    "nike": lambda e: brand(e) == "nike" and not is_jordan(e),
    "jordan": lambda e: is_jordan(e),
    "adidas": lambda e: brand(e) == "adidas",
    "new-balance": lambda e: brand(e) == "new balance",
}
CAT_NAMES = {"nike": "Nike", "jordan": "Jordan", "adidas": "Adidas", "new-balance": "New Balance"}


def brand(e): return (e.get("brand") or "").strip().lower()
def is_jordan(e): return brand(e) in JORDAN or (e.get("title") or "").lower().startswith("air jordan")


def load(fn):
    p = os.path.join(ROOT, fn)
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return []


def clean_title(t):
    return re.sub(r"\s+", " ", (t or "").replace("\xa0", " ")).strip()


def prochaine_vente(e, today):
    """Paire passée mais encore en vente plus tard dans un magasin (retailers[].date) : date de la prochaine vente."""
    d = e.get("date") or ""
    if e.get("past") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or d >= today:
        return e
    ds = sorted(str(r.get("date")) for r in e.get("retailers") or []
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("date") or "")) and str(r.get("date")) >= today)
    return dict(e, date=ds[0]) if ds else e


def collect():
    today = date.today().isoformat()
    seen, up, past = set(), [], []
    for e in load("releases.json") + load("releases_past.json"):
        i = e.get("id") or ""
        if not i or i in seen or not re.fullmatch(r"[A-Za-z0-9._-]+", i):
            continue
        if not os.path.exists(os.path.join(ROOT, "sorties", i + ".html")):
            continue
        seen.add(i)
        e = prochaine_vente(e, today)
        d = e.get("date") or "TBD"
        (up if d == "TBD" or d >= today else past).append(e)
    up.sort(key=lambda e: (e.get("date") in (None, "", "TBD"), e.get("date") or ""))
    past.sort(key=lambda e: e.get("date") or "", reverse=True)
    return up, past


def month_label(d):
    m = re.match(r"(\d{4})-(\d{2})", d or "")
    return f"{MOIS[int(m.group(2)) - 1].capitalize()} {m.group(1)}" if m else "Date à confirmer"


def day_label(d):
    m = re.match(r"\d{4}-(\d{2})-(\d{2})", d or "")
    return f"{int(m.group(2))} {COURT[int(m.group(1)) - 1]}" if m else "TBD"


def li(e):
    return (f'<li><a href="/sorties/{e["id"]}.html">{escape(clean_title(e.get("title")) or e["id"])}</a>'
            f' <span class="seo-d">{day_label(e.get("date"))}</span></li>')


def grouped(items):
    out, cur = [], None
    for e in items:
        m = month_label(e.get("date"))
        if m != cur:
            if cur is not None:
                out.append("</ul>")
            out.append(f"<h3>{m}</h3><ul>")
            cur = m
        out.append(li(e))
    if cur is not None:
        out.append("</ul>")
    return "".join(out)


CSS = ("<style>.seo-links{max-width:1100px;margin:2.5rem auto;padding:0 1.5rem;box-sizing:border-box;font-family:var(--font-body,'Barlow',sans-serif)}"
       ".seo-links h2{font-family:var(--font-display,'Bebas Neue',sans-serif);font-size:1.6rem;letter-spacing:.03em;margin:0 0 .8rem;color:var(--text,#0A0A0A)}"
       ".seo-links h2 span{color:var(--accent,#FF2D2D)}"
       ".seo-links h3{font-family:var(--font-cond,'Barlow Condensed',sans-serif);font-size:.95rem;text-transform:uppercase;letter-spacing:.06em;margin:1.2rem 0 .4rem;color:var(--muted,#666)}"
       ".seo-links ul{list-style:none;margin:0;padding:0;columns:3 260px;column-gap:2rem}"
       ".seo-links li{break-inside:avoid;padding:.18rem 0;font-size:.9rem;line-height:1.35}"
       ".seo-links a{color:var(--text,#0A0A0A);text-decoration:none}.seo-links a:hover{color:var(--accent,#FF2D2D);text-decoration:underline}"
       ".seo-links .seo-d{color:var(--muted,#888);font-size:.8rem;white-space:nowrap}"
       ".seo-links .seo-all{display:inline-block;margin-top:1rem;font-family:var(--font-cond,'Barlow Condensed',sans-serif);font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--accent,#FF2D2D)}</style>")


def block(title_html, body):
    return (f'{START}\n{CSS}<section class="seo-links" aria-label="Liste des sorties">'
            f'<h2>{title_html}</h2>{body}'
            f'<a class="seo-all" href="/{ARCHIVE}">Voir toutes les sorties →</a></section>\n{END}')


def inject(path, html_block, anchors):
    p = os.path.join(ROOT, path)
    if not os.path.exists(p):
        print(f"  {path} absent, ignoré"); return
    s = open(p, encoding="utf-8").read()
    s = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", s, flags=re.S)
    for a in anchors:
        if a in s:
            s = s.replace(a, html_block + "\n" + a, 1)
            open(p, "w", encoding="utf-8").write(s)
            print(f"  {path} : liens ajoutés")
            return
    print(f"  {path} : ancre introuvable, ignoré")


def archive_page(up, past):
    n = len(up) + len(past)
    desc = (f"Calendrier complet des sorties sneakers en France : {len(up)} sorties à venir et "
            f"{len(past)} sorties passées (Nike, Jordan, Adidas, New Balance...), avec dates, prix et liens retailers.")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Toutes les sorties sneakers — calendrier complet | SneakerDropFR</title>
<meta name="description" content="{escape(desc, quote=True)}">
<link rel="canonical" href="{SITE}/{ARCHIVE}">
<meta property="og:title" content="Toutes les sorties sneakers | SneakerDropFR">
<meta property="og:description" content="{escape(desc, quote=True)}">
<meta property="og:url" content="{SITE}/{ARCHIVE}">
<meta property="og:type" content="website">
<link rel="icon" href="/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Barlow:wght@400;600&family=Barlow+Condensed:wght@600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:#FFFFFF;--text:#0A0A0A;--accent:#FF2D2D;--muted:#666;--border:#E5E5E5;--bg-alt:#F5F5F5;
--font-display:'Bebas Neue',sans-serif;--font-body:'Barlow',sans-serif;--font-cond:'Barlow Condensed',sans-serif}}
body{{margin:0;background:var(--bg);color:var(--text);font-family:var(--font-body)}}
header{{border-bottom:1px solid var(--border);padding:1rem}}
header .in{{max-width:1200px;margin:0 auto;display:flex;gap:1.5rem;align-items:center;flex-wrap:wrap}}
header a{{color:var(--text);text-decoration:none;font-family:var(--font-cond);font-weight:700;text-transform:uppercase;letter-spacing:.05em;font-size:.9rem}}
header .logo{{font-family:var(--font-display);font-size:1.6rem;letter-spacing:.03em}}
header .logo span{{color:var(--accent)}}
h1{{font-family:var(--font-display);font-size:2.6rem;letter-spacing:.03em;max-width:1200px;margin:2rem auto .3rem;padding:0 1rem}}
h1 span{{color:var(--accent)}}
.intro{{max-width:1200px;margin:0 auto;padding:0 1rem;color:var(--muted)}}
footer{{text-align:center;padding:2rem;font-family:var(--font-cond);font-size:.8rem;color:var(--muted);border-top:1px solid var(--border);margin-top:3rem}}
footer a{{color:var(--muted)}}
</style>
</head>
<body>
<header><div class="in">
<a class="logo" href="/">SneakerDrop<span>FR</span></a>
<a href="/sorties.html">Sorties</a><a href="/restocks.html">Restocks</a><a href="/deals.html">Deals</a><a href="/raffles.html">Raffles</a>
<a href="/categories/nike.html">Nike</a><a href="/categories/jordan.html">Jordan</a><a href="/categories/adidas.html">Adidas</a><a href="/categories/new-balance.html">New Balance</a>
</div></header>
<h1>Toutes les <span>sorties</span> sneakers</h1>
<p class="intro">Le calendrier complet des sorties sneakers en France : Nike, Air Jordan, Adidas, New Balance, ASICS, Vans, Puma et bien d'autres. Chaque fiche donne la date de sortie, le prix retail et les liens vers les magasins officiels qui proposent la paire, sans revendeurs. On y retrouve {n} paires : les {len(up)} prochaines sorties, puis les {len(past)} sorties passées, mois par mois.</p>
{CSS}
<section class="seo-links"><h2>Sorties <span>à venir</span></h2>{grouped(up)}</section>
<section class="seo-links"><h2>Sorties <span>passées</span></h2>{grouped(past)}</section>
<footer>© {date.today().year} SneakerDrop FR — <a href="/">Accueil</a> · <a href="/mentions-legales.html">Mentions légales</a> · <a href="/privacy.html">Confidentialité</a></footer>
</body>
</html>
"""


def add_to_sitemap():
    p = os.path.join(ROOT, "sitemap.xml")
    if not os.path.exists(p):
        return
    s = open(p, encoding="utf-8").read()
    url = f"{SITE}/{ARCHIVE}"
    if url in s or "</urlset>" not in s:
        return
    entry = (f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{date.today().isoformat()}</lastmod>\n"
             f"    <changefreq>daily</changefreq>\n    <priority>0.8</priority>\n  </url>\n")
    open(p, "w", encoding="utf-8").write(s.replace("</urlset>", entry + "</urlset>", 1))
    print("  sitemap.xml : toutes-les-sorties.html ajoutée")


SKIP_DIRS = {".git", "_site", "tests", "node_modules", "assets", "__pycache__", "scripts", ".github"}


def add_nav_links():
    """Lien « Toutes les sorties » dans le menu (header__nav) et le pied de page de chaque page HTML.
    Dossier de travail seulement, au déploiement : rien n'est commité, les fiches ne sont pas régénérées."""
    nav_n = foot_n = 0
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            if not f.endswith(".html") or f == ARCHIVE:
                continue
            path = os.path.join(dp, f)
            try:
                s = open(path, encoding="utf-8").read()
            except Exception:
                continue
            o = s
            m = re.search(r'<nav class="header__nav">(.*?)</nav>', s, re.S)
            if m and ">BSTN Deals</a>" in m.group(1):
                s = s[:m.start(1)] + m.group(1).replace(">BSTN Deals</a>", ">Sneakers Deals</a>") + s[m.end(1):]
                m = re.search(r'<nav class="header__nav">(.*?)</nav>', s, re.S)
            if m and ARCHIVE not in m.group(1):
                a = re.search(r'<a href="/?sorties\.html"([^>]*)>[^<]*</a>', m.group(1))
                if a:
                    attrs = a.group(1)
                    if "hbtn--keep" in attrs and ".hbtn--desktop" in s and "hbtn--desktop" not in attrs:
                        attrs = attrs.replace("hbtn--keep", "hbtn--keep hbtn--desktop", 1)
                    link = f'\n        <a href="/{ARCHIVE}"{attrs}>Toutes les sorties</a>'
                    pos = m.start(1) + a.end()
                    s = s[:pos] + link + s[pos:]
                    nav_n += 1
            fm = re.search(r'<footer\b.*?</footer>', s, re.S)
            if fm and ARCHIVE not in fm.group(0):
                sm = re.search(r'<a href="/?sitemap\.xml"([^>]*)>Sitemap</a>', fm.group(0))
                if sm:
                    pos = fm.start() + sm.end()
                    s = s[:pos] + f' — <a href="/{ARCHIVE}"{sm.group(1)}>Toutes les sorties</a>' + s[pos:]
                else:
                    pos = fm.end() - len("</footer>")
                    s = s[:pos] + (f'<div style="text-align:center;font-size:.75rem;margin:.5rem 0">'
                                   f'<a href="/{ARCHIVE}" style="color:inherit">Toutes les sorties</a></div>\n  ') + s[pos:]
                foot_n += 1
            if s != o:
                open(path, "w", encoding="utf-8").write(s)
    print(f"  lien Toutes les sorties : menu {nav_n} page(s), pied de page {foot_n} page(s)")


def _num(v):
    """Prix numérique en texte (150, 91.99), ou None."""
    if isinstance(v, (int, float)) and v > 0:
        return ("%.2f" % v).rstrip("0").rstrip(".")
    if isinstance(v, str):
        t = re.sub(r"[^\d.,]", "", v).replace(",", ".")
        try:
            return _num(float(t)) if t else None
        except ValueError:
            return None
    return None


def fix_product_offers():
    """JSON-LD Product des fiches : champ offers toujours présent, avec prix retail et disponibilité.
    Dossier de travail seulement, au déploiement : rien n'est commité, les fiches ne sont pas régénérées."""
    idx = {}
    for fn_, is_past in (("releases_past.json", True), ("releases.json", False)):
        d = load(fn_)
        d = d if isinstance(d, list) else (d.get("releases") or [])
        for e in d:
            if e.get("id"):
                idx[e["id"]] = (is_past, e)
    d_ = os.path.join(ROOT, "sorties")
    if not os.path.isdir(d_):
        return
    fixed = added = noprice = 0
    for f in os.listdir(d_):
        if not f.endswith(".html"):
            continue
        path = os.path.join(d_, f)
        try:
            s = open(path, encoding="utf-8").read()
        except Exception:
            continue
        m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', s, re.S)
        if not m:
            continue
        try:
            obj = json.loads(m.group(2))
        except Exception:
            continue
        if obj.get("@type") != "Product":
            continue
        is_past, e = idx.get(f[:-5], (None, {}))
        if is_past is None:
            is_past = bool(re.search(r"Cette paire est epuisee", s))
        if not is_past:
            avail = "https://schema.org/PreOrder"
        elif e.get("still_available") or "Cette paire est epuisee" not in s:
            avail = "https://schema.org/InStock"
        else:
            avail = "https://schema.org/OutOfStock"
        base = _num(e.get("price"))
        if not base:
            pm = re.search(r"au prix retail a (\d+(?:[.,]\d+)?) €", obj.get("description") or "")
            base = _num(pm.group(1)) if pm else None
        offers = obj.get("offers")
        if isinstance(offers, dict):
            offers = [offers]
        new = []
        for o in offers or []:
            o = dict(o)
            pr = _num(o.get("price")) or base
            if not pr:
                continue
            o["price"] = pr
            o["priceCurrency"] = o.get("priceCurrency") or "EUR"
            o["availability"] = avail
            o.setdefault("itemCondition", "https://schema.org/NewCondition")
            new.append(o)
        if not new and base:
            new = [{"@type": "Offer", "url": obj.get("url") or f"https://sneakerdropfr.fr/sorties/{f}",
                    "price": base, "priceCurrency": "EUR", "availability": avail,
                    "itemCondition": "https://schema.org/NewCondition"}]
            added += 1
        if not new:
            noprice += 1
            continue
        sku = (e.get("sku") or "").strip()
        if not sku:
            sm = re.search(r'<span class="article__sku-label">SKU</span> ([^<]+)</p>', s)
            sku = sm.group(1).strip() if sm else ""
        sku = sku.replace("&#x27;", "'").replace("&amp;", "&")
        before = json.dumps(obj, sort_keys=True)
        if sku and "," not in sku and len(sku) <= 40:
            obj.setdefault("sku", sku)
            obj.setdefault("mpn", sku)
        img = obj.get("image")
        if isinstance(img, str) and img.startswith("/"):
            obj["image"] = "https://sneakerdropfr.fr" + img
        obj["offers"] = new
        if json.dumps(obj, sort_keys=True) == before:
            continue
        js = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
        s = s[:m.start(2)] + js + s[m.end(2):]
        open(path, "w", encoding="utf-8").write(s)
        fixed += 1
    print(f"  JSON-LD offers : {fixed} fiche(s) corrigée(s), dont {added} sans retailer ; {noprice} sans prix connu")


# --- Liens affiliés : uniquement les tiens (Awin 2855487) ou des liens directs vers le magasin ---
MY_AWIN = "2855487"
# Programmes Awin acceptés : awinmid -> domaine du magasin. Ajouter ici chaque nouvelle acceptation.
AWIN_OK = {"104979": "bstn.com", "20964": "solebox.com", "122628": "snipes.com", "121522": "reebok", "86255": "salomon.com"}
_TRACK = re.compile(r"^(utm_.*|cp|cjevent|cjdata|im_ref|irclickid|irgwc|awc|sv1|sv_.*|ranmid|raneaid|ransiteid|siteid|"
                    r"clickref|wgu|wgexpiry|sid|fbclid|gclid|_ga|mc_.*|irpid|sharedid|afsrc)$", re.I)
try:
    _MAP = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "direct_links.json"), encoding="utf-8"))
except Exception:
    _MAP = {}


def _strip(u):
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    p = urlsplit(u)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if not _TRACK.match(k) and not re.search(r"737541|whentocop", v, re.I) and not k.lower().startswith("ns_")]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q, safe=":/,"), p.fragment))


def _wrap(u):
    """Lien direct vers un magasin dont le programme Awin est accepté -> lien affilié à ton compte."""
    from urllib.parse import urlsplit, quote
    h = urlsplit(u).netloc.lower()
    for mid, dom in AWIN_OK.items():
        if dom in h:
            return f"https://www.awin1.com/cread.php?awinaffid={MY_AWIN}&awinmid={mid}&ued={quote(u, safe='')}"
    return u


# --- Liens de magasins : Awin 2855487 pour les 4 comptes acceptés, lien direct pour tous les autres ---
AWIN_COMPTES = {'bstn.com': '104979', 'solebox.com': '20964', 'snipes.com': '122628', 'reebok.fr': '121522', 'reebok.eu': '121522', 'reebok.com': '121522', 'salomon.com': '86255'}
_TRACE = re.compile(r'^(utm_.*|cp|cjevent|cjdata|im_ref|irclickid|irgwc|irpid|awc|sv1|sv_.*|ranmid|raneaid|ransiteid|siteid|'
                    r'clickref|wgu|wgexpiry|wgcampaignid|sid|fbclid|gclid|gclsrc|gad_.*|gbraid|wbraid|dclid|msclkid|_ga|mc_.*|sharedid|afsrc|merchantid|channable|klar_.*|cid|intsrc|ns_.*)$', re.I)
_RESEAUX = re.compile(r'(awin1\.com|zenaps\.com|webgains\.\w+|ikhnaie\.link|dpbolvw\.net|tkqlhce\.com|kqzyfj\.com|jdoqocy\.com|anrdoezrs\.net|'
                      r'emjcd\.com|qksrv\.net|afcyhf\.com|ftjcfx\.com|lduhtrp\.net|linksynergy\.com|bbgqo9\.net|pxf\.io|sjv\.io|pvxt\.net|7eer\.net|evyy\.net|ojrq\.net|'
                      r'prf\.hn|link\.whentocop\.fr)$', re.I)

def lien_propre(u, resoudre=None):
    """Lien final sans traceur tiers. None si la destination d'un lien d'affiliation est inconnue."""
    from urllib.parse import urlsplit, urlunsplit, parse_qs, parse_qsl, urlencode, quote, unquote
    if not isinstance(u, str) or not u.startswith('http'): return u
    if 'awin1.com' in u and '2855487' in u:
        m = re.search(r'[?&](?:awinmid|m)=(\d+)', u)
        if m and m.group(1) in AWIN_COMPTES.values() and not re.search(r'737541|1455575|whentocop', u, re.I): return u
    for _ in range(4):
        p = urlsplit(u.strip()); h = p.netloc.lower().split(':')[0]
        if not _RESEAUX.search(h): break
        q = parse_qs(p.query); t = ''
        for k in ('ued', 'wgtarget', 'murl', 'url', 'u', 'p'):
            v = (q.get(k) or [''])[0]
            if re.match(r'https?%3A', v, re.I): v = unquote(v)
            if v.startswith('http'): t = v; break
        if not t:
            m = re.search(r'/destination:([^?#]+)', p.path + ('?' + p.query if p.query else ''))
            if m: t = unquote(m.group(1))
        if not t and resoudre: t = resoudre(u) or ''
        if not t.startswith('http'): return None
        u = t
    else: return None
    p = urlsplit(u); h = p.netloc.lower()
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if not _TRACE.match(k) and not (k.lower() == 'source' and v.lower() in ('aw', 'awin', 'webgains')) and not re.search(r'737541|1455575|whentocop|wtc-tech', v, re.I)]
    chemin = quote(p.path, safe="/%:@!$&'()*+,;=~-._")
    propre = urlunsplit((p.scheme, p.netloc, chemin, urlencode(q, safe=':/,') if q else '', p.fragment))
    for dom, mid in AWIN_COMPTES.items():
        if h == dom or h.endswith('.' + dom):
            return f'https://www.awin1.com/cread.php?awinaffid=2855487&awinmid={mid}&ued={quote(propre, safe="")}'
    return propre


def magasin_banni(nom, u):
    """Revendeur refusé, reconnu à son nom ou à l'adresse du lien, même cachée dans un lien d'affiliation."""
    from urllib.parse import unquote
    return (nom or '').strip().lower() in ('geturbrick', 'geturbrick.com', 'get ur brick') or 'geturbrick.com' in unquote(unquote(u or '')).lower()


def direct_url(u):
    """Filet de sécurité au déploiement : même règle que l'import. Un lien non résolu reste tel quel."""
    if not isinstance(u, str) or not u.startswith("http") or "whentocop.fr/drops" in u:
        return u
    from urllib.parse import urlsplit
    p = urlsplit(u)
    if not _RESEAUX.search(p.netloc.lower()) and not re.search(r"737541|1455575|whentocop|wtc-tech|irpid=2379306", u, re.I):
        return u
    return lien_propre(u, _MAP.get) or u


_URL_RE = re.compile(r"""(["'])(https?://(?:\\.|(?!\1)[^\\])*?)\1""")


def _fix_text(s):
    from html import unescape
    def rep(m):
        raw, tail = m.group(2), ""
        if len(raw) > 3000:
            return m.group(0)
        if "\n" in raw:
            raw, tail = raw.split("\n", 1)
            tail = "\n" + tail
        bs = "\\" in raw
        v = raw.replace('\\"', '"').replace("\\/", "/") if bs else raw
        v = unescape(v) if "&" in v else v
        w = direct_url(v)
        if w == v:
            return m.group(0)
        w = w.strip()
        if "&amp;" in raw or "&quot;" in raw or "&#" in raw:
            w = w.replace("&", "&amp;")
        if bs:
            w = w.replace('"', '\\"')
        return m.group(1) + w + tail + m.group(1)
    return _URL_RE.sub(rep, s)


def _fix_json(x):
    if isinstance(x, list):
        return [_fix_json(v) for v in x]
    if isinstance(x, dict):
        return {k: _fix_json(v) for k, v in x.items()}
    if isinstance(x, str) and x.startswith("http"):
        return direct_url(x)
    return x


def fix_affiliate_links():
    """Au déploiement : remplace les liens affiliés d'autres éditeurs (WhenToCop…) dans les JSON et les pages."""
    nj = nh = 0
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            path = os.path.join(dp, f)
            if f.endswith(".json") and dp == ROOT:
                try:
                    data = json.load(open(path, encoding="utf-8"))
                except Exception:
                    continue
                new = _fix_json(data)
                if new != data:
                    json.dump(new, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2); nj += 1
            elif f.endswith(".html"):
                try:
                    s = open(path, encoding="utf-8").read()
                except Exception:
                    continue
                s2 = _fix_text(s)
                if s2 != s:
                    open(path, "w", encoding="utf-8").write(s2); nh += 1
    print(f"  liens affiliés convertis : {nj} JSON, {nh} page(s)")


DU_JS = 'var OK={"104979":1,"20964":1,"122628":1,"121522":1},ME="2855487";function du(u){try{var p=new URL(u),h=p.hostname,q=p.searchParams,t=null;if(/awin1\\.com$/.test(h)&&/cread/.test(p.pathname)){var a=q.get("awinaffid");if(a===ME)return u;if(OK[q.get("awinmid")]){q.set("awinaffid",ME);return p.toString()}t=q.get("ued")}else if(/(dpbolvw\\.net|tkqlhce\\.com|kqzyfj\\.com|jdoqocy\\.com|anrdoezrs\\.net)$/.test(h))t=q.get("url");else if(/linksynergy\\.com$/.test(h))t=q.get("murl");else if(/(pxf|sjv)\\.io$/.test(h))t=q.get("u");else if(/ikhnaie/.test(h))t=q.get("wgtarget");else if(/prf\\.hn$/.test(h)){var m=u.match(/destination:([^/?#]+)/);t=m?decodeURIComponent(m[1]):null}if(t&&t.indexOf("http")===0)u=t;else if(/awin1\\.com$/.test(h))return u;var r=new URL(u),ch=false;Array.from(r.searchParams.keys()).forEach(function(k){var v=r.searchParams.get(k)||"";if(/^(utm_|cjevent|cjdata|im_ref|irclickid|irpid|awc|sv1|sv_|ns_|clickref|sharedid|afsrc|wgu|wgexpiry)/i.test(k)||/737541|whentocop/i.test(v)){r.searchParams.delete(k);ch=true}});return ch?r.toString():u}catch(e){return u}}'

AFF_JS = ('<script id="aff-first">(function(){var A=["bstn","solebox","snipes"];'
          'function rk(r){var n=((r&&r.name)||"").toLowerCase().trim();for(var i=0;i<A.length;i++){if(n.indexOf(A[i])===0)return i}return 9}'
          'function fix(x,d){if(!x||typeof x!=="object"||d>6)return x;if(Array.isArray(x)){for(var i=0;i<x.length;i++)fix(x[i],d+1);return x}'
          'if(Array.isArray(x.retailers)&&x.retailers.length>1){x.retailers=x.retailers.map(function(r,i){return[r,i]})'
          '.sort(function(a,b){return rk(a[0])-rk(b[0])||a[1]-b[1]}).map(function(p){return p[0]})}'
          'for(var k in x){if(typeof x[k]==="string"&&x[k].indexOf("http")===0)x[k]=du(x[k]);else if(x[k]&&typeof x[k]==="object")fix(x[k],d+1)}return x}' + DU_JS +
          'var j=Response.prototype.json;Response.prototype.json=function(){return j.call(this).then(function(v){try{return fix(v,0)}catch(e){return v}})}})();</script>')


def add_affiliate_sort():
    """Pages qui affichent les sorties depuis les JSON : retailers affiliés (BSTN, Solebox, Snipes) en tête,
    quel que soit l'ordre des données. Dossier de travail seulement, au déploiement."""
    n = 0
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and d != "sorties"]
        for f in fns:
            if not f.endswith(".html"):
                continue
            path = os.path.join(dp, f)
            try:
                s = open(path, encoding="utf-8").read()
            except Exception:
                continue
            if 'id="aff-first"' in s or ".json()" not in s or "<head>" not in s:
                continue
            s = s.replace("<head>", "<head>\n" + AFF_JS, 1)
            open(path, "w", encoding="utf-8").write(s)
            n += 1
    print(f"  tri affiliés en tête : {n} page(s)")


def _incomplete(e):
    """Paire sans aucun magasin et sans date confirmée (ou à venir sans prix) : fiche vide, jamais affichée."""
    if not isinstance(e, dict) or not e.get("id") or e.get("retailers"):
        return False
    d = str(e.get("date") or "").strip()
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})$", d)
    if m:
        d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    if not re.match(r"\d{4}-\d{2}-\d{2}$", d):
        return True
    return d >= date.today().isoformat() and not _num(e.get("price"))


def hide_incomplete():
    """Au déploiement (dossier de travail, sans commit) : retire des flux JSON, des fiches et du sitemap
    les paires vides (ex. anciennes entrées Sneaker News sans magasin ni date)."""
    blocked = set()
    try:
        blocked |= set(json.load(open(os.path.join(ROOT, "scripts", "fiches_masquees.json"), encoding="utf-8")))
    except Exception:
        pass

    banned = ("stockx", "goat", "limited resell", "klekt", "restocks", "laced", "stadium goods",
              "flight club", "alias", "bump", "geturbrick")

    def strip(v):
        rets = v.get("retailers")
        if not isinstance(rets, list) or not rets:
            return v
        def refuse(r):      # nom du magasin et nom de domaine seulement (« Climacool Laced » n'est pas le revendeur Laced)
            from urllib.parse import unquote
            t = " ".join([str(r.get("name") or "")] + re.findall(r"https?://([^/?#&]+)", unquote(unquote(str(r.get("url") or ""))))).lower()
            return any(b in t or b.replace(" ", "") in t for b in banned)
        keep = [r for r in rets if not (isinstance(r, dict) and refuse(r))]
        if len(keep) == len(rets):
            return v
        if not keep:
            blocked.add(v.get("id"))
        return dict(v, retailers=keep)

    def clean(x):
        if isinstance(x, list):
            out = []
            for v in x:
                if isinstance(v, dict) and v.get("id"):
                    v = strip(v)
                if isinstance(v, dict) and v.get("id") and (_incomplete(v) or v["id"] in blocked):
                    blocked.add(v["id"]); continue
                out.append(clean(v))
            return out
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        return x

    for fn in ("releases.json", "releases_past.json", "weekly_data.json", "bstn_upcoming.json"):
        p = os.path.join(ROOT, fn)
        if not os.path.exists(p):
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        new = clean(data)
        if new != data:
            json.dump(new, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    n = 0
    for i in blocked:
        f = os.path.join(ROOT, "sorties", i + ".html")
        if os.path.exists(f):
            os.remove(f); n += 1
    sm = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(sm) and blocked:
        s = open(sm, encoding="utf-8").read()
        s2 = re.sub(r"\s*<url>\s*<loc>[^<]*/sorties/([^<]+)\.html</loc>.*?</url>",
                    lambda m: "" if m.group(1) in blocked else m.group(0), s, flags=re.S)
        if s2 != s:
            open(sm, "w", encoding="utf-8").write(s2)
    print(f"  paires incomplètes masquées : {len(blocked)} ({n} fiche(s) retirée(s))")


THEME_FAB = (
    '<style id="sdf-theme-fab">#theme-toggle.sdf-theme-fab{position:fixed;left:14px;bottom:14px;z-index:9998;'
    'width:44px;height:44px;border-radius:50%;border:1px solid rgba(0,0,0,.15);background:#fff;color:#0A0A0A;'
    'font-size:1.15rem;line-height:1;display:flex;align-items:center;justify-content:center;cursor:pointer;'
    'box-shadow:0 4px 14px rgba(0,0,0,.18)}'
    'html[data-theme="dark"] #theme-toggle.sdf-theme-fab{background:#1A1A1A;color:#F0F0F0;border-color:#2C2C2C}</style>'
    '<button id="theme-toggle" class="sdf-theme-fab" type="button" aria-label="Basculer mode sombre/clair" '
    'title="Mode sombre / clair">🌙</button>'
)


def add_theme_everywhere():
    """Au déploiement (dossier de travail, sans commit) : mode nuit sur toutes les pages.
    Ajoute si besoin le script commun du thème, les styles sombres et un bouton flottant."""
    n_js = n_css = n_btn = 0
    import hashlib
    def _ver(f):
        try:
            return hashlib.md5(open(os.path.join(ROOT, f), "rb").read()).hexdigest()[:8]
        except Exception:
            return "1"
    VER = {f: _ver(f) for f in ("assets/js/common.js", "assets/js/theme.js", "assets/css/dark.css", "assets/js/dark-fix.js")}
    for dp, dns, fns in os.walk(ROOT):
        rel = os.path.relpath(dp, ROOT)
        if rel.split(os.sep)[0] in ("images", ".git", "node_modules", "scripts", ".github"):
            dns[:] = []
            continue
        for f in fns:
            if not f.endswith(".html"):
                continue
            path = os.path.join(dp, f)
            try:
                s = open(path, encoding="utf-8").read()
            except Exception:
                continue
            if "<head" not in s or "</body>" not in s:
                continue
            o = s
            head_add = ""
            if "assets/js/common.js" not in s and "assets/js/theme.js" not in s:
                head_add += '<script src="/assets/js/theme.js"></script>'
                n_js += 1
            top = os.path.relpath(path, ROOT) in ("index.html", "sorties.html")
            if not top and "assets/css/shared.css" not in s and "assets/css/dark.css" not in s:
                head_add += '<link rel="stylesheet" href="/assets/css/dark.css" />'
                n_css += 1
            if "assets/js/dark-fix.js" not in s:
                head_add += '<script src="/assets/js/dark-fix.js" defer></script>'
            if head_add:
                s = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + head_add, s, count=1)
            # Version des fichiers communs : le navigateur recharge la dernière version
            for f, v in VER.items():
                s = re.sub(r'(["\'(])/' + re.escape(f) + r'(\?v=[0-9a-f]+)?(["\')])', lambda m: m.group(1) + "/" + f + "?v=" + v + m.group(3), s)
            has = 'id="theme-toggle"' in s
            if (not has or os.path.relpath(path, ROOT) == "restocks.html") and 'id="theme-toggle-fab"' not in s and 'class="sdf-theme-fab"' not in s:
                fab = THEME_FAB if not has else THEME_FAB.replace('id="theme-toggle"', 'id="theme-toggle-fab"').replace("#theme-toggle.sdf-theme-fab", "#theme-toggle-fab.sdf-theme-fab")
                i = s.rfind("</body>")
                s = s[:i] + fab + s[i:]
                n_btn += 1
            if s != o:
                open(path, "w", encoding="utf-8").write(s)
    print(f"  mode nuit : script ajouté {n_js}, styles sombres {n_css}, bouton {n_btn}")


def main():
    hide_incomplete()
    fix_affiliate_links()
    try:
        add_theme_everywhere()
    except Exception as e:
        print("  mode nuit : erreur", e)
    up, past = collect()
    print(f"SEO links : {len(up)} à venir, {len(past)} passées (fiches existantes)")
    if not up and not past:
        print("  aucune fiche, rien à faire"); return
    open(os.path.join(ROOT, ARCHIVE), "w", encoding="utf-8").write(archive_page(up, past))
    print(f"  {ARCHIVE} : {len(up) + len(past)} liens")
    dated = [e for e in up if re.match(r"\d{4}-\d{2}-\d{2}$", e.get("date") or "")]
    home = block("Prochaines <span>sorties</span>", grouped(dated[:60]))
    inject("index.html", home, ['<footer class="footer">', "</body>"])
    inject("sorties.html", home, ['<footer class="footer">', "</body>"])
    for slug, f in CATS.items():
        cu = [e for e in dated if f(e)]
        cp = [e for e in past if f(e)][:80]
        body = ""
        if cu:
            body += grouped(cu)
        if cp:
            body += '<h2 style="margin-top:2rem">Dernières <span>sorties</span></h2>' + grouped(cp)
        if body:
            inject(f"categories/{slug}.html",
                   block(f"Sorties <span>{CAT_NAMES[slug]}</span>", body), ["<footer", "</body>"])
    add_to_sitemap()
    add_nav_links()
    fix_product_offers()
    add_affiliate_sort()
    deals_meta()
    apply_noindex()
    strip_resell_html()
    try:
        light_cards()
    except Exception as e:
        print("  cartes claires : erreur", e)
    try:
        inject_hide_script()
    except Exception as e:
        print("  sorties masquées : erreur", e)
    try:
        uniformize_layout()
    except Exception as e:
        print("  charte commune : erreur", e)


# ─── Fiches : cartes « Paires similaires » claires (var(--bg)), mode nuit conservé ───
CARD_CSS = ('<style id="sdf-cards">'
            '.related-card{background:var(--bg);border:1px solid var(--border)}'
            '.related-card:hover{border-color:var(--text)}'
            '.related-card__brand{color:var(--muted)}'
            '.related-card__title{color:var(--text)}'
            'html[data-theme="dark"] .related-card{background:#1A1A1A;border-color:#2C2C2C}'
            'html[data-theme="dark"] .related-card__title{color:#F0F0F0}'
            'html[data-theme="dark"] .related-card__brand{color:rgba(255,255,255,.45)}'
            '</style>')

def light_cards():
    d = os.path.join(ROOT, "sorties")
    n = 0
    if not os.path.isdir(d):
        return
    for fn in os.listdir(d):
        if not fn.endswith(".html"):
            continue
        p = os.path.join(d, fn)
        h = open(p, encoding="utf-8").read()
        if "related-card" not in h or 'id="sdf-cards"' in h or "</head>" not in h:
            continue
        open(p, "w", encoding="utf-8").write(h.replace("</head>", CARD_CSS + "</head>", 1))
        n += 1
    print(f"  cartes claires : {n} fiche(s)")


# ─── Sorties masquées à l'affichage (assets/js/sdf-hide.js), releases.json intact ───
def inject_hide_script():
    tag = '<script src="/assets/js/sdf-hide.js"></script>'
    n = 0
    for dp, dns, fns in os.walk(ROOT):
        rel = os.path.relpath(dp, ROOT)
        if rel.split(os.sep)[0] in ("sorties", ".git", "images", "node_modules", "tests"):
            continue
        for fn in fns:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dp, fn)
            if os.path.relpath(p, ROOT) == "index.html":
                continue  # index.html : balise posée à la main, jamais réécrit ici
            h = open(p, encoding="utf-8").read()
            if "sdf-hide.js" in h or not re.search(r"releases(_past)?\.json|weekly_data\.json|releases-main\.js", h):
                continue
            if "</title>" in h:
                h = h.replace("</title>", "</title>\n  " + tag, 1)
            elif "<head>" in h:
                h = h.replace("<head>", "<head>\n  " + tag, 1)
            else:
                continue
            open(p, "w", encoding="utf-8").write(h)
            n += 1
    print(f"  sorties masquées : script ajouté sur {n} page(s)")


# ─── Charte commune : même en-tête, même pied de page et même police que les fiches ───
SDU_FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />'
             '<link href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;600;700;900'
             '&family=Barlow+Condensed:wght@400;600;700;900&family=Bebas+Neue&display=swap" rel="stylesheet" />')
SDU_CSS = """<style id="sdu-css">
html body{font-family:'Barlow',sans-serif}
.sdu-header{position:sticky;top:0;z-index:100;background:rgba(255,255,255,.97);backdrop-filter:blur(12px);border-bottom:1px solid #E5E5E5;margin:0;padding:0;width:auto;box-shadow:none}
.sdu-header *{box-sizing:border-box}
.cal-grid{grid-template-columns:repeat(7,minmax(0,1fr))!important}
.cal-grid>*{min-width:0}
.cat-card__ret-btn{font-size:.7rem!important}
h1.cal-month-title{margin:0;font-weight:400}
.sdu-header{display:block!important;max-width:none!important;justify-content:initial!important}
.sdu-in{width:100%}
html:not([data-theme="dark"]) .art-hero,html:not([data-theme="dark"]) .art-header{background:#F5F5F5;color:#0A0A0A;border-bottom:1px solid #E5E5E5}
html:not([data-theme="dark"]) .art-hero__meta,html:not([data-theme="dark"]) .art-header__date,html:not([data-theme="dark"]) .art-header__back{color:#555}
html:not([data-theme="dark"]) .art-hero__meta strong{color:#0A0A0A}
html:not([data-theme="dark"]) .hero:has(> div > span.tag){background:#F5F5F5;color:#0A0A0A;border-bottom:1px solid #E5E5E5}
.hero:has(> div > span.tag) .tag{background:#FF2D2D}
html:not([data-theme="dark"]) .hero:has(> div > span.tag) .meta{color:#555}
.sdu-in{max-width:1100px;margin:0 auto;padding:0 1.5rem;display:flex;align-items:center;gap:.75rem;height:56px}
.sdu-logo{display:flex;align-items:center;gap:.45rem;font-family:'Barlow Condensed',sans-serif;font-size:1.15rem;font-weight:900;letter-spacing:.04em;color:#0A0A0A;text-decoration:none;flex-shrink:0;text-transform:none}
.sdu-logo img{display:block;width:30px;height:30px}
.sdu-logo .sdu-fr{opacity:.45}
.sdu-sp{flex:1}
.sdu-nav{display:flex;align-items:center;gap:.5rem;margin:0;padding:0;background:none;border:0}
.sdu-b{font-family:'Barlow Condensed',sans-serif;font-weight:900;font-size:.82rem;letter-spacing:.06em;text-transform:uppercase;padding:.42rem .9rem;border-radius:6px;white-space:nowrap;display:inline-flex;align-items:center;text-decoration:none;background:#0A0A0A;color:#fff;border:1px solid #0A0A0A;transition:background .15s,border-color .15s;line-height:1.2}
.sdu-b:hover{background:#FF2D2D;border-color:#FF2D2D;color:#fff}
.sdu-b.sdu-tg{background:#FF2D2D;border-color:#FF2D2D}
.sdu-b.sdu-tg:hover{background:#cc2222;border-color:#cc2222}
.sdu-theme{background:#fff;border:1px solid #E5E5E5;border-radius:6px;padding:.3rem .55rem;cursor:pointer;font-size:.9rem;line-height:1}
@media(max-width:640px){.sdu-hide{display:none}}
.sdu-footer{background:#F5F5F5;border-top:1px solid #E5E5E5;padding:2rem 0;margin:0;color:#777;text-align:left}
.sdu-footer .sdu-fi{max-width:1100px;margin:0 auto;padding:0 1.5rem;display:flex;align-items:center;flex-wrap:wrap;gap:1rem;justify-content:space-between}
.sdu-footer .sdu-logo{font-size:1rem}.sdu-footer .sdu-logo img{width:26px;height:26px}
.sdu-copy{font-size:.82rem;color:#777;flex:1;min-width:200px;margin:0}
.sdu-links{display:flex;gap:1rem}
.sdu-links a{font-family:'Barlow Condensed',sans-serif;font-size:.78rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#777;text-decoration:none}
.sdu-links a:hover{color:#0A0A0A}
.sdu-legal{max-width:1100px;margin:.75rem auto 0;padding:0 1.5rem;font-size:.75rem;color:#777}
.sdu-legal a{color:#777}
html[data-theme="dark"] .sdu-header{background:rgba(15,15,15,.97);border-color:#2a2a2a}
html[data-theme="dark"] .sdu-logo{color:#F0F0F0}
html[data-theme="dark"] .sdu-b{background:#F0F0F0;color:#0A0A0A;border-color:#F0F0F0}
html[data-theme="dark"] .sdu-b.sdu-tg{background:#FF2D2D;color:#fff;border-color:#FF2D2D}
html[data-theme="dark"] .sdu-theme{background:#1a1a1a;border-color:#2a2a2a}
html[data-theme="dark"] .sdu-footer{background:#141414;border-color:#2a2a2a}
html[data-theme="dark"] .sdu-links a:hover{color:#F0F0F0}
</style>"""
SDU_LOGO = ('<a href="/" class="sdu-logo"><img src="/assets/images/sneakerdropfr-logo.svg" alt="SneakerDropFR" '
            'width="30" height="30"><span>SneakerDrop<span class="sdu-fr">FR</span></span></a>')
SDU_HEADER = ('<header class="sdu-header"><div class="sdu-in">' + SDU_LOGO + '<div class="sdu-sp"></div>'
              '<nav class="sdu-nav">'
              '<a href="/deals.html" class="sdu-b sdu-hide">Sneakers Deals</a>'
              '<a href="/sorties.html" class="sdu-b sdu-hide">Sorties</a>'
              '<a href="/restocks.html" class="sdu-b sdu-hide">Restocks</a>'
              '<a href="/blog/" class="sdu-b sdu-hide">Blog</a>'
              '<a href="https://t.me/SneakersDropsFR" target="_blank" rel="noopener" class="sdu-b sdu-tg">Telegram</a>'
              '{extra}</nav></div></header>')
SDU_FOOTER = ('<footer class="sdu-footer"><div class="sdu-fi">' + SDU_LOGO +
              '<p class="sdu-copy">Veille sneakers — alertes restocks, promos et drops en temps réel.</p>'
              '<div class="sdu-links"><a href="https://t.me/SneakersDropsFR" target="_blank" rel="noopener">Telegram</a>'
              '<a href="https://www.tiktok.com/@sneakerdropfr" target="_blank" rel="noopener">TikTok</a>'
              '<a href="https://www.instagram.com/sneakerdropfr/" target="_blank" rel="noopener">Instagram</a></div></div>'
              '<div class="sdu-legal"><a href="/privacy.html">Politique de confidentialité</a> — '
              '<a href="/mentions-legales.html">Mentions légales</a> — <a href="/a-propos.html">À propos</a> — '
              '<a href="/sitemap.xml">Sitemap</a></div></footer>')
SDU_SKIP = {"index.html"}


def uniformize_layout():
    """Au déploiement (dossier de travail, sans commit) : en-tête, pied de page et police des fiches
    sur toutes les autres pages (sauf l'accueil et les fiches, déjà conformes)."""
    n = 0
    for dp, dns, fns in os.walk(ROOT):
        rel = os.path.relpath(dp, ROOT)
        if rel.split(os.sep)[0] in ("images", ".git", "node_modules", "scripts", ".github", "sorties", "tests", "assets"):
            dns[:] = []
            continue
        for f in fns:
            if not f.endswith(".html"):
                continue
            path = os.path.join(dp, f)
            r = os.path.relpath(path, ROOT).replace(os.sep, "/")
            if r in SDU_SKIP:
                continue
            try:
                s = open(path, encoding="utf-8").read()
            except Exception:
                continue
            if "<body" not in s or "</body>" not in s or 'id="sdu-css"' in s:
                continue
            if re.search(r'<meta[^>]+http-equiv="refresh"', s, re.I):
                continue
            b = s.find(">", s.find("<body")) + 1
            head, body = s[:b], s[b:]
            m = re.search(r"<(header|nav)\b[^>]*>", body)
            extra = ""
            if m and m.start() < 3000:
                tag = m.group(1)
                j = body.find("</" + tag + ">", m.start())
                old = body[m.start():j + len(tag) + 3]
                ids = re.findall(r'id="([^"]+)"', old)
                if "theme-toggle" in ids:
                    extra = '<button id="theme-toggle" class="sdu-theme" type="button" aria-label="Mode sombre / clair">🌙</button>'
                stubs = "".join(f'<span id="{i}" hidden></span>' for i in ids if i != "theme-toggle")
                body = body[:m.start()] + SDU_HEADER.replace("{extra}", extra) + stubs + body[j + len(tag) + 3:]
            else:
                body = SDU_HEADER.replace("{extra}", "") + body
                head = head.replace("<style>", "<style>body{padding-top:0!important}", 1) if "<style>" in head else head
            k = body.rfind("<footer")
            if k >= 0:
                e = body.find("</footer>", k) + len("</footer>")
                body = body[:k] + SDU_FOOTER + body[e:]
            else:
                i = body.rfind("</body>")
                body = body[:i] + SDU_FOOTER + body[i:]
            # Référencement : canonique, description et titre H1 manquants
            if 'rel="canonical"' not in head and r != "404.html":
                url = "https://sneakerdropfr.fr/" + ("" if r == "index.html" else r[:-10] if r.endswith("/index.html") else r)
                head = head.replace("</head>", f'<link rel="canonical" href="{url}">' + "</head>", 1)
            if not re.search(r'<meta\s+name="description"', head) and r != "404.html":
                t = re.search(r"<title>(.*?)</title>", head, re.S)
                if t:
                    d = re.sub(r"\s+", " ", t.group(1)).replace(" | SneakerDrop FR", "").strip()
                    head = head.replace("</head>", f'<meta name="description" content="{d} : les prix et les liens directs vers BSTN, mis à jour chaque jour sur SneakerDropFR.">' + "</head>", 1)
            if "<h1" not in body:
                if r == "calendar.html":
                    body = re.sub(r'<div( class="cal-month-title" id="cal-month-title">[^<]*</)div>', r"<h1\1h1>", body, count=1)
                elif r == "sorties.html":
                    body = re.sub(r'<h2( class="section-title">[^<]*</)h2>', r"<h1\1h1>", body, count=1)
            add = SDU_CSS if "family=Barlow:" in head else SDU_FONTS + SDU_CSS
            head = head.replace("</head>", add + "</head>", 1)
            open(path, "w", encoding="utf-8").write(head + body)
            n += 1
    print(f"  charte commune : {n} page(s) alignée(s) sur les fiches")


DEALS_TITLE = "Soldes BSTN, Snipes et Solebox : sneakers en promo | SneakerDropFR"
DEALS_DESC = ("Soldes BSTN, Snipes et Solebox : les sneakers en promo chez nos magasins partenaires, "
              "mises à jour chaque jour, avec les prix et les liens directs vers les boutiques officielles.")


def deals_cartes(s):
    """deals.html : écrit les cartes du premier onglet dans la page, au lieu de les attendre du script (le bas de page ne saute plus)."""
    m = re.search(r"^const BD=(\[.*\]);?\s*$", s, re.M)
    vide, compteur, appel = '<div class="grid" id="g-bstn"></div>', '<div class="cnt" id="n-bstn"></div>', "\nrdr('bstn');"
    if not m or any(s.count(x) != 1 for x in (vide, compteur, appel)):
        return s
    try:
        paires = [x for x in json.loads(m.group(1)) if x.get("name") and x.get("url")]
        if not paires:
            return s
        e, cartes = lambda t: escape(str(t or ""), quote=True), []
        for x in sorted(paires, key=lambda x: (not x.get("date"), x.get("date") or "")):
            prix, d = x.get("price"), str(x.get("date") or "")
            prix = "%.2f €" % prix if isinstance(prix, (int, float)) else str(prix or "")
            cartes.append('<div class="card"><a href="' + e(x["url"]) + '" target="_blank" rel="noopener sponsored">'
                          + ('<img class="ci" src="' + e(x["img"]) + '" alt="" loading="lazy" onerror="this.style.display=\'none\'">' if x.get("img") else "")
                          + '<div class="cb"><div class="cp">' + e(x.get("brand")) + '</div><div class="cn">' + e(x["name"]) + '</div><div class="pr">'
                          + e(prix.replace(".", ",")) + "</div>" + ('<div class="dt">📅 ' + e(d[:10]) + "</div>" if d and d != "TBD" else "") + "</div></a></div>")
    except (ValueError, TypeError, AttributeError):
        return s
    n = len(cartes)
    s = s.replace(vide, vide.replace("></div>", ">" + "".join(cartes) + "</div>"))
    s = s.replace(compteur, compteur.replace("></div>", ">" + str(n) + " paire" + ("s" if n > 1 else "") + "</div>"))
    return s.replace(appel, "")


def deals_meta():
    """deals.html est régénéré chaque jour hors du dépôt : titre, description et canonical réappliqués au déploiement."""
    p = os.path.join(ROOT, "deals.html")
    if not os.path.exists(p):
        return
    s = open(p, encoding="utf-8").read()
    o = s
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>" + DEALS_TITLE + "</title>", s, count=1, flags=re.S)
    tags = ('<meta name="description" content="' + DEALS_DESC + '">\n'
            '<link rel="canonical" href="https://sneakerdropfr.fr/deals.html">\n'
            '<meta property="og:title" content="' + DEALS_TITLE + '">\n'
            '<meta property="og:description" content="' + DEALS_DESC + '">\n'
            '<meta property="og:url" content="https://sneakerdropfr.fr/deals.html">')
    s = re.sub(r'<meta name="description"[^>]*>\s*', "", s)
    s = re.sub(r'<link rel="canonical"[^>]*>\s*', "", s)
    s = re.sub(r'<meta property="og:(?:title|description|url)"[^>]*>\s*', "", s)
    s = s.replace("</title>", "</title>\n" + tags, 1)
    s = deals_cartes(s)
    if s != o:
        open(p, "w", encoding="utf-8").write(s)
        print("  deals.html : titre et description SEO appliqués")


def apply_noindex():
    """Fiches /sorties/ listées dans scripts/fiches_noindex.json : meta robots noindex, follow (appliqué au déploiement)."""
    p = os.path.join(ROOT, "scripts", "fiches_noindex.json")
    if not os.path.exists(p):
        return
    n = 0
    for slug in json.load(open(p, encoding="utf-8")):
        fp = os.path.join(ROOT, "sorties", slug + ".html")
        if not os.path.exists(fp):
            continue
        s = open(fp, encoding="utf-8").read()
        if 'name="robots"' in s:
            s2 = re.sub(r'<meta name="robots"[^>]*>', '<meta name="robots" content="noindex, follow">', s, count=1)
        else:
            s2 = s.replace("<head>", '<head>\n  <meta name="robots" content="noindex, follow">', 1)
        if s2 != s:
            open(fp, "w", encoding="utf-8").write(s2)
            n += 1
    print(f"  noindex : {n} fiche(s)")


_RESELL_SEC = re.compile(r'<div class="retailers-section"><h3 class="retailers-section__title">[^<]*Resell</h3><div class="retailers-list">.*?</div></div>', re.S)
_RESELL_CMP = re.compile(r'<div class="price-comparator">(?:(?!price-comparator__source).)*?<span class="price-comparator__saving"[^>]*>[^<]*</span><span class="price-comparator__source">[^<]*</span></div>', re.S)
_BANNED_BUY = re.compile(r'\s*<a class="article__buy" href="https?://[^"]*(?:goat\.com|stockx\.com|klekt|laced\.|flightclub|stadiumgoods|restocks\.net|geturbrick|alias\.)[^"]*"[^>]*>.*?</a>', re.S | re.I)
_BANNED_A = re.compile(r'<a class="retailer"[^>]*>(?:(?!</a>).)*?retailer__name">(?:StockX|GOAT|Limited Resell|Klekt|Restocks|Laced|Stadium Goods|Flight Club|Alias|Bump|Geturbrick)<(?:(?!</a>).)*</a>', re.S | re.I)


def strip_resell_html():
    """Au déploiement : retire des fiches toute section « Resell », tout comparateur de prix de revente et tout lien vers un revendeur banni."""
    n = 0
    d = os.path.join(ROOT, "sorties")
    for fn in os.listdir(d):
        if not fn.endswith(".html"):
            continue
        p = os.path.join(d, fn)
        s = open(p, encoding="utf-8").read()
        s2 = _BANNED_BUY.sub("", _BANNED_A.sub("", _RESELL_SEC.sub("", _RESELL_CMP.sub("", s))))
        s2 = re.sub(r'\s*<section class="article__retailers"><h2>Où <span>acheter</span></h2>\s*</section>', "", s2)
        if s2 != s:
            open(p, "w", encoding="utf-8").write(s2); n += 1
    print(f"  revendeurs retirés : {n} fiche(s)")


if __name__ == "__main__":
    try:
        from pages_bstn import pages_bstn
        pages_bstn(os.path.abspath(ROOT))
    except Exception as ex:
        print("  pages BSTN : laissées telles quelles :", ex)
    main()
    try:
        from pages_bstn import liens_valides
        liens_valides(os.path.abspath(ROOT))
    except Exception as ex:
        print("  pages BSTN : liens non vérifiés :", ex)
    try:
        from pages_communes import pages_communes
        pages_communes(os.path.abspath(ROOT))
    except Exception as ex:
        print("  ERREUR pages communes :", ex)
