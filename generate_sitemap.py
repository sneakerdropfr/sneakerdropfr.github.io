#!/usr/bin/env python3
"""
Génère automatiquement sitemap.xml depuis les fichiers .html du repo.
Exécuté par GitHub Actions à chaque push.
"""
import glob, hashlib, json, os, re, subprocess
from datetime import date

BASE_URL = "https://sneakerdropfr.fr"
TODAY = date.today().isoformat()

# Vraie date de modification de chaque page. L'empreinte de son contenu est gardée à côté de la date, en commentaire (<!-- v:... -->) :
# même empreinte = même date ; empreinte différente = page modifiée aujourd'hui. Google peut ainsi repérer les pages à relire.
FICHES_REFAITES = "2027-01-02"      # dernière modification de toutes les fiches (02/01 : guides du blog). Aucune fiche n'a une date plus ancienne. À changer seulement si elles changent vraiment toutes.
MODIFIEES_DEPUIS = {"adidas-bw-trainer-core-black-gum-lb5509": "2027-01-01", "adidas-bw-trainer-off-white-gum-lb5508": "2027-01-01", "asics-gel-ds-trainer-sp-wmns-dark-truffle-pink-sand-1203b482-020": "2027-01-01", "asics-gel-kayano-14-black-dusted-brown-1203b248-001": "2027-01-01", "asics-gel-kayano-14-linen-stone-1203b248-020": "2027-01-01", "asics-gel-kayano-14-white-black-1203b248-100": "2027-01-01", "asics-gel-kayano-20-anthracite-pebble-1203a388-030": "2027-01-01", "asics-gel-nyc-2-0-black-graphite-grey-1203b236-001": "2027-01-01", "asics-gel-nyc-anthracite-fog-1203a383-030": "2027-01-01", "new-balance-204l-turtledove-sea-salt-u204l3mj": "2027-01-01", "new-balance-983-bright-sky-u9837di": "2027-01-01", "nike-air-max-goadome-low-sp-smoke-grey-iq0641-002": "2026-12-31", "nike-moon-shoe-wmns-black-linen-ju4302-001": "2027-01-01", "perks-and-mini-asics-gel-stratus-mc-black-black-1203b168-002": "2026-12-31"}
CHAQUE_JOUR = {"index.html", "restocks.html", "en-stock.html", "deals.html", "bstn-deals.html", "bstn-promos.html"}      # contenu renouvelé chaque jour


def lire(f, defaut):
    try:
        with open(f, encoding="utf-8") as h:
            return json.load(h)
    except Exception:
        return defaut


def texte(f):
    with open(f, encoding="utf-8", errors="replace") as h:
        return h.read()


try:
    AVANT = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>(?:(?!</url>).)*?(?:<!-- v:(\w+) -->\s*)?</url>", texte("sitemap.xml"), re.S)}
except OSError:
    AVANT = {}
STOCK = (lire("stock.json", {}) or {}).get("paires") or {}
FICHES = {}
for x in lire("releases_past.json", []) + lire("releases.json", []):
    FICHES[x.get("id")] = (x, json.dumps([str(x.get(k) or "") for k in ("title", "date", "price", "sku", "image_url", "colorway", "editorial")]
                                         + sorted((m.get("name") or "").lower() for m in x.get("retailers") or []) + [x.get("id") in STOCK], ensure_ascii=False))


def derniere_modif(f):
    """Date du dernier commit du fichier (vide si l'historique manque)."""
    try:
        return subprocess.run(["git", "log", "-1", "--format=%cs", "--", f], capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def dates(loc, contenu, depart, mini=""):
    """Date et empreinte. « depart » : date utilisée la première fois, tant qu'aucune empreinte n'existe."""
    v = hashlib.sha1(contenu.encode("utf-8")).hexdigest()[:10]
    d, w = AVANT.get(loc, ("", None))
    if w:
        return {"lastmod": min(max(d, mini), TODAY) if w == v else TODAY, "v": v}
    return {"lastmod": min(max((depart if d else "") or TODAY, mini), TODAY), "v": v}


def fiches_de(f):
    """Contenu des pages qui listent des sorties : il change quand une fiche de la page change."""
    m = {"categories/nike.html": "nike", "categories/jordan.html": "jordan", "categories/adidas.html": "adidas", "categories/new-balance.html": "new balance"}.get(f)
    return "".join(sorted(e for x, e in FICHES.values() if not m or m in (str(x.get("brand")) + " " + str(x.get("title"))).lower()))

# Pages avec leur priorité et fréquence
PAGE_CONFIG = {
    "index.html":        {"priority": "1.0", "changefreq": "daily",   "path": "/"},
    "sorties.html":      {"priority": "0.9", "changefreq": "daily",   "path": "/sorties.html"},
    "raffles.html":      {"priority": "0.9", "changefreq": "daily",   "path": "/raffles.html"},
    "calendar.html":     {"priority": "0.9", "changefreq": "daily",   "path": "/calendar.html"},
    "hype-picks.html":   {"priority": "0.8", "changefreq": "weekly",  "path": "/hype-picks.html"},
    "deals.html":        {"priority": "0.7", "changefreq": "weekly",  "path": "/deals.html"},
    "bstn-deals.html":   {"priority": "0.7", "changefreq": "daily",   "path": "/bstn-deals.html"},
    "bstn-promos.html":  {"priority": "0.7", "changefreq": "daily",   "path": "/bstn-promos.html"},
    "restocks.html":     {"priority": "0.8", "changefreq": "daily",   "path": "/restocks.html"},
    "en-stock.html":     {"priority": "0.9", "changefreq": "daily",   "path": "/en-stock.html"},
    "code-promo-bstn.html": {"priority": "0.6", "changefreq": "weekly", "path": "/code-promo-bstn.html"},
    "categories/nike.html": {"priority": "0.8", "changefreq": "daily", "path": "/categories/nike.html"},
    "categories/jordan.html": {"priority": "0.8", "changefreq": "daily", "path": "/categories/jordan.html"},
    "categories/adidas.html": {"priority": "0.8", "changefreq": "daily", "path": "/categories/adidas.html"},
    "categories/new-balance.html": {"priority": "0.8", "changefreq": "daily", "path": "/categories/new-balance.html"},
    "mentions-legales.html": {"priority": "0.3", "changefreq": "monthly", "path": "/mentions-legales.html"},
    "a-propos.html":     {"priority": "0.4", "changefreq": "monthly", "path": "/a-propos.html"},
}

urls = []

# Pages principales configurées
for fname, cfg in PAGE_CONFIG.items():
    if os.path.exists(fname):
        urls.append({
            "loc": BASE_URL + cfg["path"],
            **({"lastmod": TODAY, "v": ""} if fname in CHAQUE_JOUR else
               dates(BASE_URL + cfg["path"], fiches_de(fname), TODAY) if fname in ("sorties.html", "calendar.html", "raffles.html", "hype-picks.html") or fname.startswith("categories/") else
               dates(BASE_URL + cfg["path"], texte(fname), derniere_modif(fname))),
            "changefreq": cfg["changefreq"],
            "priority": cfg["priority"]
        })

# Liste complète des sorties (page créée à la mise en ligne par scripts/seo_links.py)
loc = BASE_URL + "/toutes-les-sorties.html"
urls.append({"loc": loc, **dates(loc, fiches_de(""), TODAY), "changefreq": "daily", "priority": "0.8"})

# Pages blog/ (articles archivés : fichiers conservés, retirés du sitemap)
ARCHIVES = {"comment-fonctionnent-raffles-sneakers-france", "air-jordan-vs-adidas-quel-investissement-2026", "comment-revendre-sneakers-meilleur-prix", "top-10-sneakers-fort-resell-2026", "meilleurs-sneakers-nike-2026", "nike-kd19-orange-crush"}
for fpath in sorted(glob.glob("blog/*.html")):
    slug = os.path.basename(fpath).replace(".html", "")
    if slug in ARCHIVES:
        continue
    loc = f"{BASE_URL}/blog/" if slug == "index" else f"{BASE_URL}/blog/{slug}.html"
    urls.append({
        "loc": loc,
        **dates(loc, texte(fpath), derniere_modif(fpath)),
        "changefreq": "monthly",
        "priority": "0.6"
    })

# Pages sorties/ individuelles (fiches en noindex : retirées du sitemap, voir scripts/fiches_noindex.json)
try:
    NOINDEX = set(json.load(open("scripts/fiches_noindex.json", encoding="utf-8")))
except Exception:
    NOINDEX = set()
for fpath in sorted(glob.glob("sorties/*.html")):
    fname = os.path.basename(fpath)
    slug = fname.replace(".html", "")
    if slug in NOINDEX:
        continue
    try:
        if 'http-equiv="refresh"' in open(fpath, encoding="utf-8").read(2000):
            continue  # page de redirection
    except Exception:
        pass
    loc = f"{BASE_URL}/sorties/{slug}.html"
    urls.append({
        "loc": loc,
        **dates(loc, FICHES[slug][1] if slug in FICHES else texte(fpath), MODIFIEES_DEPUIS.get(slug, FICHES_REFAITES), FICHES_REFAITES),
        "changefreq": "monthly",
        "priority": "0.6"
    })

# Générer le XML
lines = ['''<?xml version="1.0" encoding="UTF-8"?>''',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']

for u in urls:
    lines.append(f'''  <url>
    <loc>{u["loc"]}</loc>
    <lastmod>{u["lastmod"]}</lastmod>
    <changefreq>{u["changefreq"]}</changefreq>
    <priority>{u["priority"]}</priority>{"<!-- v:" + u["v"] + " -->" if u.get("v") else ""}
  </url>''')

lines.append('</urlset>')

sitemap = "\n".join(lines) + "\n"

with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write(sitemap)

print(f"sitemap.xml généré — {len(urls)} URLs, {sum(u['lastmod'] == TODAY for u in urls)} datées d'aujourd'hui")
