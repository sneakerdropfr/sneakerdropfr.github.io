#!/usr/bin/env python3
"""Au déploiement (dossier de travail, sans commit), sur toutes les pages :
Google Analytics chargé seulement après accord, bandeau cookies lisible sur mobile, Skimlinks retiré,
liens affiliés signalés (rel=sponsored), taille des photos indiquée ; accueil : titre, description, fiche d'identité.
Appelé à la fin de seo_links.py. Peut tourner plusieurs fois sans effet supplémentaire."""
import hashlib, json, os, re, struct, sys

TITRE = "Sorties sneakers 2026 : dates Nike, Jordan, Adidas"
DESCR = ("Calendrier des sorties sneakers en France : Nike, Jordan, Adidas, New Balance. "
         "Dates, prix et liens vers les magasins, avec alertes Telegram gratuites.")
SKIP = {".git", ".github", "node_modules", "scripts", "images", "_site", "tests"}
STYLE = (
    '<style id="sdf-commun">#cookie-banner{display:none!important}'
    '#sdf-cookies{position:fixed;left:12px;right:12px;bottom:12px;z-index:10000;max-width:460px;margin:0 auto;box-sizing:border-box;'
    'background:#fff;color:#222;border:1px solid #ddd;border-radius:12px;padding:14px 16px;box-shadow:0 6px 24px rgba(0,0,0,.18);'
    'font-family:Barlow,Arial,sans-serif;font-size:14px;line-height:1.4}'
    '#sdf-cookies p{margin:0 0 10px;color:inherit}#sdf-cookies a{color:inherit;text-decoration:underline}'
    '#sdf-cookies div{display:flex;gap:10px}'
    '#sdf-cookies button{flex:1;min-height:44px;border-radius:8px;border:1px solid #0a0a0a;background:#0a0a0a;color:#fff;font:700 14px Barlow,Arial,sans-serif;cursor:pointer}'
    '#sdf-cookies-lien{display:block;margin:10px auto;padding:8px;background:none;border:0;color:#767676;font:13px Barlow,Arial,sans-serif;text-decoration:underline;cursor:pointer}'
    'html[data-theme="dark"] #sdf-cookies{background:#1a1a1a;color:#eee;border-color:#333}'
    'html[data-theme="dark"] #sdf-cookies button{background:#f0f0f0;color:#0a0a0a;border-color:#f0f0f0}'
    'html[data-theme="dark"] #sdf-cookies-lien{color:#aaa}'
    ':where(img[data-sdf-t]){height:auto}'
    # Place réservée pendant le chargement des paires, pour que la page ne saute pas
    '#top-pick-card:empty{min-height:360px}#drops-semaine{min-height:100vh}#releases-loading,.cat-loading{min-height:100vh;box-sizing:border-box}'
    '#hype-grid{min-height:80vh}#cal-loading{min-height:600px;box-sizing:border-box}#cal-stats:empty{min-height:62px}'
    '@media(max-width:700px){#top-pick-card:empty{min-height:488px}#cal-stats:empty{min-height:107px}}</style>')
IDENTITE = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "@id": "https://sneakerdropfr.fr/#organisation", "name": "SneakerDropFR", "url": "https://sneakerdropfr.fr/",
     "logo": "https://sneakerdropfr.fr/LOGO",
     "sameAs": ["https://www.tiktok.com/@sneakerdropfr", "https://www.instagram.com/sneakerdropfr/", "https://t.me/SneakersDropsFR"]},
    {"@type": "WebSite", "@id": "https://sneakerdropfr.fr/#site", "name": "SneakerDropFR", "url": "https://sneakerdropfr.fr/",
     "inLanguage": "fr-FR", "publisher": {"@id": "https://sneakerdropfr.fr/#organisation"}}]}
LOGOS = ("assets/images/logo.png", "assets/logo.png", "assets/images/og-cover.jpg")

_GA = re.compile(r'[ \t]*<script\b[^>]*\bsrc="https://www\.googletagmanager\.com/gtag/js[^"]*"[^>]*>\s*</script>\n?', re.I)
_SKIM = re.compile(r'[ \t]*<script\b[^>]*\bsrc="(?:https?:)?//s\.skimresources\.com/[^"]*"[^>]*>\s*</script>\n?', re.I)
_BLOCS = re.compile(r'(<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->)', re.S | re.I)
_LIEN = re.compile(r'<a\b[^>]*\bhref="https://www\.awin1\.com/[^>]*>', re.I)
_IMG = re.compile(r'<img\b[^>]*>', re.I)


def taille(chemin):
    """(largeur, hauteur) d'une image PNG, JPEG ou WebP, lue dans son en-tête ; None sinon."""
    try:
        with open(chemin, "rb") as f:
            d = f.read(65536)
            if d[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", d[16:24])
            if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
                t = d[12:16]
                if t == b"VP8X":
                    return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
                if t == b"VP8 ":
                    w, h = struct.unpack("<HH", d[26:30]); return w & 0x3FFF, h & 0x3FFF
                if t == b"VP8L":
                    n = int.from_bytes(d[21:25], "little"); return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
            if d[:2] == b"\xff\xd8":
                i = 2
                while True:
                    f.seek(i); m = f.read(9)
                    if len(m) < 9 or m[0] != 0xFF:
                        return None
                    if m[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                        h, w = struct.unpack(">HH", m[5:9]); return w, h
                    i += 2 + struct.unpack(">H", m[2:4])[0]
    except Exception:
        pass
    return None


def _rel(m):
    t = m.group(0)
    r = re.search(r'\brel="([^"]*)"', t, re.I)
    if r:
        mots = r.group(1).split()
        if "sponsored" in mots:
            return t
        return t[:r.start(1)] + " ".join(mots + ["sponsored"]) + t[r.end(1):]
    return t[:-1].rstrip("/ ") + ' rel="sponsored noopener">'


def pages_communes(racine):
    n = {"pages": 0, "analytics": 0, "skimlinks": 0, "liens": 0, "images": 0}
    js = os.path.join(racine, "assets", "js", "site-commun.js")
    v = hashlib.md5(open(js, "rb").read()).hexdigest()[:8]
    balise = f'{STYLE}<script src="/assets/js/site-commun.js?v={v}" defer></script>\n'
    tailles = {}

    def img(m):
        t = m.group(0)
        s = re.search(r'\bsrc="(?:https://sneakerdropfr\.fr)?/((?:images|assets)/[^"?]+)', t)
        if not s or re.search(r'\b(width|height)=', t):
            return t
        p = s.group(1)
        if p not in tailles:
            tailles[p] = taille(os.path.join(racine, p))
        if not tailles[p]:
            return t
        n["images"] += 1
        return f'<img data-sdf-t width="{tailles[p][0]}" height="{tailles[p][1]}"' + t[4:]

    for dp, dns, fns in os.walk(racine):
        dns[:] = [d for d in dns if d not in SKIP]
        for f in fns:
            if not f.endswith(".html"):
                continue
            p = os.path.join(dp, f)
            a = s = open(p, encoding="utf-8").read()
            if "</head>" not in s:
                continue
            s, k = _GA.subn("", s); n["analytics"] += k
            s, k = _SKIM.subn("", s); n["skimlinks"] += k
            parts = _BLOCS.split(s)
            for i in range(0, len(parts), 2):
                b = parts[i]
                n["liens"] += sum("sponsored" not in x for x in _LIEN.findall(b))
                parts[i] = _IMG.sub(img, _LIEN.sub(_rel, b))
            s = "".join(parts)
            if 'id="sdf-commun"' not in s:
                s = s.replace("</head>", balise + "</head>", 1)
            if p == os.path.join(racine, "index.html"):
                s = re.sub(r"<title>.*?</title>", lambda _: f"<title>{TITRE}</title>", s, count=1, flags=re.S)
                s = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + DESCR + m.group(2), s, count=1)
                if 'id="sdf-identite"' not in s:
                    logo = next((x for x in LOGOS if os.path.exists(os.path.join(racine, x))), "")
                    d = json.dumps(IDENTITE, ensure_ascii=False).replace("LOGO", logo)
                    s = s.replace("</head>", f'<script id="sdf-identite" type="application/ld+json">{d}</script>\n</head>', 1)
            if f == "privacy.html" and dp == racine:
                s = re.sub(r"<p>Google Analytics utilise des cookies pour mesurer l'audience\..*?</p>",
                           "<p>Google Analytics utilise des cookies pour mesurer l'audience. Il n'est chargé qu'après votre accord. "
                           "Vous pouvez changer d'avis à tout moment avec le lien « Gérer les cookies » en bas de chaque page.</p>", s, count=1, flags=re.S)
            if s != a:
                open(p, "w", encoding="utf-8").write(s); n["pages"] += 1
    print(f"  pages communes : {n['pages']} page(s), Analytics direct retiré {n['analytics']}, Skimlinks retiré {n['skimlinks']}, "
          f"liens affiliés signalés {n['liens']}, tailles de photos {n['images']}")


if __name__ == "__main__":
    pages_communes(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "."))
