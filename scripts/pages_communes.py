#!/usr/bin/env python3
"""Au déploiement (dossier de travail, sans commit), sur toutes les pages :
Google Analytics chargé seulement après accord, bandeau cookies lisible sur mobile, Skimlinks retiré,
liens affiliés signalés (rel=sponsored), taille des photos indiquée ; accueil : titre, description, fiche d'identité.
Polices servies par le site (assets/fonts) avec une police d'attente de même taille, pour que la page ne bouge pas.
Fiches : « Paires similaires » choisies par modèle, marque et date, réparties sur toutes les fiches.
Appelé à la fin de seo_links.py. Peut tourner plusieurs fois sans effet supplémentaire."""
import datetime, hashlib, html, json, math, os, re, struct, sys

TITRE = "Sorties sneakers 2026 : dates Nike, Jordan, Adidas"
DESCR = ("Calendrier des sorties sneakers en France : Nike, Jordan, Adidas, New Balance. "
         "Dates, prix et liens vers les magasins, avec alertes Telegram gratuites.")
SKIP = {".git", ".github", "node_modules", "scripts", "images", "_site", "tests"}
STYLE = (
    '<style id="sdf-commun">html:root:root .drop-card__img-wrap,html:root:root .top-pick__img-wrap,html:root:root .raffle-single__img,html:root:root .raffle-carousel-item__img,html:root:root .src img,html:root:root .restock-card__img,html:root:root .es-photo,html:root:root .article__img-wrap,html:root:root .related-card__img{background:#fff!important}'
    '#cookie-banner{display:none!important}'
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
    'html:not([data-theme="dark"]) :is(.footer__legal,.footer__legal a,.hero__brands,.hero__sub,.sdu-copy,#sdf-cookies-lien){color:#666}'
    # Place réservée pendant le chargement des paires, pour que la page ne saute pas
    '#top-pick-card:empty{min-height:360px}#drops-semaine{min-height:100vh}#releases-loading,.cat-loading{min-height:100vh;box-sizing:border-box}'
    '#hype-grid{min-height:80vh;align-content:start}html:root:root .drop-card .btn-retailer--more{color:rgba(255,255,255,.8);border:1px dashed rgba(255,255,255,.35);background:transparent}html:root:root .drop-card .btn-retailer--more:hover{color:#fff;border-color:#fff}#cal-loading{min-height:600px;box-sizing:border-box}#cal-stats:empty{min-height:62px}'
    '@media(max-width:700px){#top-pick-card:empty{min-height:488px}#cal-stats:empty{min-height:107px}}</style>')
IDENTITE = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "@id": "https://sneakerdropfr.fr/#organisation", "name": "SneakerDropFR", "url": "https://sneakerdropfr.fr/",
     "logo": "https://sneakerdropfr.fr/LOGO",
     "sameAs": ["https://www.tiktok.com/@sneakerdropfr", "https://www.instagram.com/sneakerdropfr/", "https://t.me/SneakersDropsFR"]},
    {"@type": "WebSite", "@id": "https://sneakerdropfr.fr/#site", "name": "SneakerDropFR", "url": "https://sneakerdropfr.fr/",
     "inLanguage": "fr-FR", "publisher": {"@id": "https://sneakerdropfr.fr/#organisation"}}]}
LOGOS = ("assets/images/logo.png", "assets/logo.png", "assets/apple-touch-icon.png")

def _police(nom, fichier, graisse):
    return (f"@font-face{{font-family:'{nom}';font-weight:{graisse};font-display:swap;src:url(/assets/fonts/{fichier}-{graisse}.woff2) format('woff2')}}")


def _attente(nom, graisse, taille_, haut, bas):
    # Police déjà présente sur l'appareil, ramenée aux dimensions de la vraie
    src = ("local('Arial Bold'),local('Arial-BoldMT'),local('Liberation Sans Bold'),local('Roboto Bold'),local('Roboto-Bold'),local('Helvetica Bold')" if graisse != "400" and graisse != "400 900"
           else "local('Arial'),local('ArialMT'),local('Liberation Sans'),local('Roboto'),local('Helvetica')")
    return f"@font-face{{font-family:'{nom} Attente';font-weight:{graisse};src:{src};size-adjust:{taille_}%;ascent-override:{haut}%;descent-override:{bas}%;line-gap-override:0%}}"


POLICES = ('<link rel="preload" href="/assets/fonts/bebas-neue-400.woff2" as="font" type="font/woff2" crossorigin>'
           '<link rel="preload" href="/assets/fonts/barlow-condensed-700.woff2" as="font" type="font/woff2" crossorigin>'
           '<link rel="preload" href="/assets/fonts/barlow-condensed-900.woff2" as="font" type="font/woff2" crossorigin>'
           '<link rel="preload" href="/assets/fonts/barlow-400.woff2" as="font" type="font/woff2" crossorigin>'
           '<style id="sdf-polices">' + _police("Bebas Neue", "bebas-neue", 400)
           + "".join(_police("Barlow", "barlow", g) for g in (400, 500, 600, 700, 900))
           + "".join(_police("Barlow Condensed", "barlow-condensed", g) for g in (400, 600, 700, 800, 900))
           + _attente("Bebas Neue", "400 900", 56.9, 158.1, 52.7)
           + _attente("Barlow", "400", 92.4, 108.2, 21.6) + _attente("Barlow", "500 900", 90.2, 110.9, 22.2)
           + _attente("Barlow Condensed", "400", 70.7, 141.4, 28.3) + _attente("Barlow Condensed", "500 900", 68.5, 146, 29.2)
           + "</style>\n")
_GF = re.compile(r'[ \t]*<link\b[^>]*\bhref="https://fonts\.(?:googleapis|gstatic)\.com[^"]*"[^>]*>\n?', re.I)
_FAM = re.compile(r"'(Bebas Neue|Barlow Condensed|Barlow)'\s*,(?!\s*'\1 Attente')")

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


# ─── « Paires similaires » : même modèle d'abord, puis même marque et dates voisines, liens répartis sur toutes les fiches ───
_SECTION = re.compile(r'<section class="related">.*?</section>', re.S)
_VIDES = set("x the and of og se sp qs retro low mid high wmns w gs ps td made in usa uk day days for de la le et to with a an "
             "white black grey gray blue red green pink brown sail cream yellow orange purple silver gold navy beige bone olive "
             "university light dark pale core cloud summit triple multi color gum total sport game royal".split())
_ENFANT = re.compile(r"\b(gs|td|ps|bp|infant|toddler|preschool|kids|grade school|golf(?! le fleur)|cleat|spike)\b", re.I)
NB_CARTES = 6


def _groupe(x):
    m = (x.get("brand") or "").strip().lower(); t = (x.get("title") or "").lower()
    if "jordan" in m or re.search(r"\bair jordan\b", t):
        return "jordan"
    if m in ("sneaker files", ""):
        return next((k for k in ("nike", "adidas", "new balance", "asics", "puma", "salomon", "vans", "converse", "reebok") if k in t), m)
    return "nike" if m == "nike sb" else m


def _mots(x):
    t = re.sub(r"[\"“”«»].*$", "", (x.get("title") or "").lower())        # le coloris entre guillemets ne compte pas
    t = re.sub(r"[^a-z0-9.]+", " ", t.replace("é", "e").replace("è", "e"))
    marque = set(re.findall(r"[a-z0-9]+", _groupe(x) + " nike air adidas originals"))
    return {m.strip(".") for m in t.split()} - _VIDES - marque - {""}


def _prix(v):
    try:
        f = float(re.search(r"\d+(?:[.,]\d+)?", str(v)).group(0).replace(",", "."))
    except (AttributeError, ValueError):
        return ""
    return (f"{f:.0f}" if f == int(f) else f"{f:.2f}".replace(".", ",")) + " €" if f else ""


def _jours(d):
    try:
        return datetime.date.fromisoformat((d or "")[:10]).toordinal()
    except ValueError:
        return None


_MODELES = {
    "jordan": [r"(?:jordan|aj) ?(\d{1,2})\b", r"(spizike|luka \d|tatum \d|zion \d|legacy 312)"],
    "nike": [r"(air force 1|af1)\b", r"(dunk)\b", r"air (max (?:plus|dn8?|bw|\d+|[a-z]+))", r"(kobe \d+)", r"(lebron \d+|lebron)", r"(kd \d+)", r"(book \d+)", r"\b(ja \d+)", r"(sabrina \d+)",
             r"(mind 00\d)", r"(cryoshot)", r"(foamposite)", r"(shox)", r"(pegasus)", r"(vomero)", r"(air rift)", r"(moon shoe)", r"(huarache)", r"(cortez)", r"(blazer)", r"(air more uptempo|uptempo)",
             r"(flightposite)", r"(field general)", r"(p-?6000)", r"(total 90)", r"(griffey)", r"(astro ?grabber)", r"(air superfly)", r"(zoom [a-z0-9]+)"],
    "adidas": [r"(samba)", r"(gazelle)", r"(handball spezial)", r"(superstar)", r"(stan smith)", r"(campus)", r"(megaride)", r"(adistar)", r"(bw army)", r"(bw trainer)", r"(evo sl)", r"(adios)", r"(adizero)",
               r"(sl ?72)", r"(taekwondo)", r"(tokyo)", r"(forum)", r"(powerphase)", r"(hyperboost)", r"(climacool)", r"(anthony edwards|\bae ?\d)", r"(yeezy)", r"(hawaii)", r"(tobacco)", r"(london)", r"(spzl|spezial)", r"(believe that)", r"\b(a\.?e\.? ?\d)", r"(holo peak)", r"(f50)", r"(zx ?\d+)", r"(terrex)"],
    "asics": [r"(gel-? ?[a-z]+)", r"(skyhand)", r"(gel-?\d+|gt-?\d+)", r"(novablast)", r"(superblast)"],
    "new balance": [r"\b(?:m|u|w|ml|mt|bb|wrpd|made in usa )?(\d{3,4})(?:v\d|[a-z]{0,2}\d?)?\b", r"(abzorb)", r"(gator run)", r"(allerdale)", r"(mt10)"],
    "salomon": [r"(xt-? ?\w+|acs \w+|speedcross|rx \w+)"], "puma": [r"(suede|speedcat|mostro|palermo|hali|lafrance|clyde)"], "converse": [r"(shai|chuck|bronco|jack|weapon|pro leather|one star)"],
    "vans": [r"(old skool|authentic|slip-?on|sk8|era|half cab)"], "reebok": [r"(club c|question|pump|classic|workout)"], "saucony": [r"(omni|ride|triumph|jazz|shadow)"],
}
_AVANT = {"jordan": "aj", "new balance": "nb"}


def _modele(x):
    """Modèle de la paire (« aj4 », « nikedunk »…) ou None s'il n'est pas reconnu. L'année et la référence ne comptent pas."""
    g = _groupe(x); t = (x.get("title") or "").lower()
    if g != "new balance":
        t = re.sub(r"\b20[12]\d\b(?! ?s\b)", " ", t)
    for motif in _MODELES.get(g, ()):
        m = re.search(motif, t)
        if m:
            k = re.sub(r"[^a-z0-9]", "", m.group(1)); return _AVANT.get(g, g) + {"af1": "airforce1", "airmoreuptempo": "uptempo"}.get(k, k)
    return None


_MARQUES = re.compile(r"\b(nike|sb|air|jordan|brand|adidas|originals|new balance|nb|asics|puma|salomon|vans|converse|reebok|saucony|crocs)\b", re.I)


def _collabs(x):
    """Partenaires d'une collaboration : « Cactus Plant Flea Market x Nike… » → {cactusplantfleamarket}."""
    p = re.split(r"\s+[x×]\s+", (x.get("title") or "").lower())
    noms = {re.sub(r"[^a-z0-9]", "", z) for z in p[:-1] if not _MARQUES.search(z)}
    t = re.sub(r"[^a-z0-9]", "", (x.get("title") or "").lower())
    noms |= {k for k, m in (("cactusplantfleamarket", ("cactusplantfleamarket", "cpfm")), ("travisscott", ("travisscott",)), ("nigelsylvester", ("nigelsylvester",)), ("offwhite", ("offwhite", "virgilabloh")),
                            ("palace", ("palace",)), ("corteiz", ("corteiz",)), ("badbunny", ("badbunny",)), ("willychavarria", ("willychavarria",)), ("joefreshgoods", ("joefreshgoods",))) if any(z in t for z in m)}
    return noms - {""}


def _hauteur(x):
    m = re.search(r"\b(low|mid|high|hi)\b", (x.get("title") or "").lower())
    return m and m.group(1)[:2]


def paires_similaires(racine):
    """Refait la section « Paires similaires » de chaque fiche. Une carte ne mène jamais à une page absente ou redirigée."""
    lire = lambda *c: json.load(open(os.path.join(racine, *c), encoding="utf-8"))
    dossier = os.path.join(racine, "sorties"); fiches = {}; pages = {}
    for x in lire("releases_past.json") + lire("releases.json"):
        p = os.path.join(dossier, f"{x.get('id')}.html")
        if x.get("id") and os.path.exists(p):
            h = open(p, encoding="utf-8").read()
            if 'http-equiv="refresh"' not in h:
                fiches[x["id"]] = x; pages[x["id"]] = h
    try:
        exclues = {re.sub(r"^sorties/|\.html$", "", str(k)) for k in lire("scripts", "fiches_noindex.json")}
    except Exception:
        exclues = set()

    def photo(x):
        u = x.get("image_url") or ""
        return bool(u) and (u.startswith("http") or os.path.exists(os.path.join(racine, u.lstrip("/").split("?")[0])))

    info = {k: (_groupe(x), _mots(x), _jours(x.get("date"))) for k, x in fiches.items()}
    cibles = [k for k, x in fiches.items() if k not in exclues and photo(x) and not _ENFANT.search(x.get("title") or "")]
    freq = {}
    for k in fiches:
        for m in info[k][1]:
            freq[m] = freq.get(m, 0) + 1
    poids = {m: math.log(1 + len(fiches) / n) for m, n in freq.items()}
    marques = {}
    for k in cibles:
        marques.setdefault(info[k][0], []).append(k)
    maxi = max(12, 2 * NB_CARTES * len(fiches) // max(1, len(cibles)))        # aucune paire ne revient plus souvent que ça

    def proche(a, b):
        (ga, ma, ja), (gb, mb, jb) = info[a], info[b]
        commun = sum(poids[m] for m in ma & mb); tout = sum(poids[m] for m in ma | mb) or 1
        ecart = abs(ja - jb) if ja and jb else 365
        return 10 * commun / tout + (3 if ga == gb else 0) + 2 * math.exp(-ecart / 45)

    # Même modèle d'abord (une Jordan 4 propose des Jordan 4), y compris les fiches hors Google s'il en manque ; ensuite seulement la même marque
    modele = {k: _modele(x) for k, x in fiches.items()}; haut = {k: _hauteur(x) for k, x in fiches.items()}; famille = {}
    for k, x in fiches.items():
        if modele[k] and photo(x) and not _ENFANT.search(x.get("title") or ""):
            famille.setdefault(modele[k], []).append(k)
    collab = {k: _collabs(x) for k, x in fiches.items()}; par_collab = {}
    for k in fiches:
        if photo(fiches[k]) and not _ENFANT.search(fiches[k].get("title") or ""):
            for c in collab[k]:
                par_collab.setdefault(c, []).append(k)
    en_cible = set(cibles); allie = lambda a, b: bool(collab[a] & collab[b]); meme = lambda a, b: bool(modele[a]) and modele[a] == modele[b]
    recus = dict.fromkeys(fiches, 0); choix = {}
    for a in sorted(fiches, key=lambda k: (fiches[k].get("date") or "", k)):
        groupe = [b for b in marques.get(info[a][0], []) if b != a]
        if len(groupe) < NB_CARTES:
            groupe = [b for b in cibles if b != a]
        groupe = (set(groupe) | set(famille.get(modele[a], [])) | {b for c in collab[a] for b in par_collab.get(c, [])}) - {a}
        notes = sorted(groupe, key=lambda b: ((0 if b in en_cible else 1) if meme(a, b) else 2 if allie(a, b) else 3 + (recus[b] >= maxi),
                                              -(proche(a, b) + (1.5 if haut[a] == haut[b] else 0) + (4 if meme(a, b) and allie(a, b) else 1.5 if bool(collab[a]) == bool(collab[b]) else 0) - 0.12 * recus[b]), b))
        choix[a] = notes[:NB_CARTES]
        for b in choix[a]:
            recus[b] += 1
    # Une fiche trop peu reliée prend la place de la paire la plus reliée, sur les fiches qui lui ressemblent le plus
    for b in sorted(cibles, key=lambda k: (recus[k], k)):
        if recus[b] >= 3:
            continue
        for a in sorted((k for k in fiches if k != b and b not in choix[k]), key=lambda k: (-proche(k, b), k))[:80]:
            rang = lambda k: 2 if meme(a, k) else 1 if allie(a, k) else 0
            cede = [k for k in choix[a] if rang(k) <= rang(b)]      # une paire plus proche (modèle, collaboration) ne cède pas sa place
            fort = max(cede, key=lambda k: (recus[k], k), default=None)
            if fort is None or recus[fort] <= 4:
                continue
            choix[a][choix[a].index(fort)] = b; recus[fort] -= 1; recus[b] += 1
            if recus[b] >= 3:
                break

    n = 0
    for a, h in pages.items():
        if not choix[a] or not _SECTION.search(h):
            continue
        cartes, autres = [], []
        for b in sorted(choix[a], key=lambda k: (0 if meme(a, k) else 1 if allie(a, k) else 2, -proche(a, k), k)):
            x = fiches[b]; e = lambda v: html.escape(str(v or ""), quote=True); m = (x.get("brand") or "").strip()
            (cartes if meme(a, b) or allie(a, b) else autres).append(f'<a href="/sorties/{b}.html" class="related-card"><div class="related-card__img"><img src="{e(x["image_url"])}" alt="{e(x.get("title"))}" loading="lazy"></div>'
                          f'<div class="related-card__body"><div class="related-card__brand">{e("" if m == "Sneaker Files" else m)}</div>'
                          f'<div class="related-card__title">{e(x.get("title"))}</div><div class="related-card__price">{_prix(x.get("price"))}</div></div></a>')
        # Même modèle ou même collaboration d'un côté, autres paires de la marque de l'autre
        bloc = lambda t, c: f'<h2>{t}</h2><div class="related-grid">{"".join(c)}</div>' if c else ""
        contenu = bloc("Paires <span>similaires</span>", cartes) + bloc("À voir <span>aussi</span>", autres).replace("<h2>", '<h2 style="margin-top:2rem">' if cartes else "<h2>")
        s = _SECTION.sub(lambda _: f'<section class="related">{contenu}</section>', h, count=1)
        if s != h:
            open(os.path.join(dossier, a + ".html"), "w", encoding="utf-8").write(s)
        n += 1
    v = sorted(recus[k] for k in cibles) or [0]
    print(f"  paires similaires : {n} fiche(s), {len(cibles)} paires proposées, liens reçus par paire : {v[0]} à {v[-1]}")


_MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
_GRILLE = re.compile(r'(<div class="restocks-grid" id="restocks-grid">).*?(</div>\s*<section class="restock-info")', re.S)


_CSS_RESTOCK = ('<style id="sdf-restock">.restock-card__title{margin:0}.rc__link{justify-content:space-between;gap:.75rem;text-transform:none;letter-spacing:0;padding:.5rem .7rem;min-height:44px}'
                '.rc__link b{display:block;text-transform:uppercase;letter-spacing:.04em}.rc__link small{display:block;font-weight:600;opacity:.75;font-size:.8rem}.rc__link span:last-child{white-space:nowrap}'
                '.rc__link s{opacity:.55;margin-right:.35rem;font-weight:600}.rc__plus{font-family:var(--font-cond);font-size:.82rem;font-weight:700;text-decoration:underline;color:var(--text)}</style>')


def restocks_dans_la_page(racine, s):
    """Page Restocks : les tailles vraiment revenues, tirées des relevés de stock des derniers jours (scripts/vrais_restocks.py)."""
    import sys
    sys.path.insert(0, os.path.join(racine, "scripts"))
    from vrais_restocks import releves, restocks
    e = lambda v: html.escape(str(v or ""), quote=True); mtn = datetime.datetime.now(datetime.timezone.utc)
    if not _GRILLE.search(s):
        return s
    fiches = {x["id"]: x for f in ("releases_past.json", "releases.json") for x in json.load(open(os.path.join(racine, f), encoding="utf-8"))}
    try:
        L = releves(racine)
    except Exception as err:
        L = []; print(f"  restocks : historique illisible ({type(err).__name__} {err})")
    if L and (mtn - L[-1][0]).total_seconds() > STOCK_VALABLE_H * 3600:
        L = []      # relevé trop vieux : on n'affirme rien
    NOMS = {"jordan": "Jordan", "nike": "Nike", "adidas": "Adidas", "new balance": "New Balance", "asics": "ASICS"}
    cartes, marques = [], {}; fr = lambda z: z.replace("_", " ").replace(".", ",")
    for r in restocks(L, fiches, mtn):
        x = fiches[r["id"]]; f = os.path.join(racine, "sorties", r["id"] + ".html"); photo = x.get("image_url") or ""
        if len(cartes) >= 48 or not os.path.exists(f) or 'http-equiv="refresh"' in open(f, encoding="utf-8").read(3000):
            continue
        if not photo or (photo.startswith("/") and not os.path.exists(os.path.join(racine, photo.lstrip("/").split("?")[0]))):
            continue
        m = _groupe(x); m = NOMS.get(m, m.title()); marques[m] = marques.get(m, 0) + 1
        page = f"/sorties/{e(r['id'])}.html#acheter"; loc = r["quand"] + datetime.timedelta(hours=_decalage(r["quand"])); jour = (mtn + datetime.timedelta(hours=_decalage(mtn))).date()
        quand = {0: "aujourd'hui", 1: "hier"}.get((jour - loc.date()).days, f"{_JOURS[loc.weekday()]} {loc.day} {_MOIS[loc.month - 1]}")
        liens = ""
        for q in r["m"][:3]:
            tailles = " · ".join(fr(z) for z in q["r"][:8]) + (f" + {len(q['r']) - 8}" if len(q["r"]) > 8 else "")
            barre = "<s>" + _prix(q["o"]) + "</s>" if q.get("o") else ""; avant = "env. " if q.get("c") else "dès " if q.get("v") else ""
            liens += (f'<a class="rc__link" href="{e(q["u"])}" target="_blank" rel="noopener nofollow sponsored"><span><b>{e(q["n"])}</b><small>De retour en {tailles}</small></span>'
                      f'<span>{barre}{avant}{_prix(q["p"])}</span></a>')
        cartes.append(f'<article class="restock-card" data-brand="{e(m)}"><a class="restock-card__img" href="{page}"><img src="{e(photo)}" alt="{e(x.get("title"))}" loading="lazy" width="300" height="300"></a><div class="restock-card__body">'
                      f'<div class="restock-card__date">Repéré {quand}</div><h2 class="restock-card__title"><a href="{page}">{e(x.get("title"))}</a></h2><div class="restock-card__retailers">{liens}</div>'
                      f'<a class="rc__plus" href="{page}">Toutes les tailles et tous les magasins →</a></div></article>')
    if cartes:
        n = f"{len(cartes)} restock{'s' if len(cartes) > 1 else ''}"; loc = L[-1][0] + datetime.timedelta(hours=_decalage(L[-1][0])); n += f" · relevé le {loc:%d/%m} à {loc.hour} h {loc:%M}"
        s = s.replace("<!-- MARQUES -->", "".join(f'<button class="filter-btn" data-brand="{e(k)}">{e(k)} ({v})</button>' for k, v in sorted(marques.items(), key=lambda z: (-z[1], z[0]))), 1)
        contenu = "".join(cartes)
    else:
        n = "Aucun restock repéré"; contenu = '<div class="restock-empty" style="grid-column:1/-1"><p>Aucun retour de tailles repéré ces derniers jours.</p><p><a href="/en-stock.html" style="text-decoration:underline">Voir toutes les paires encore en stock</a></p></div>'
    s = _GRILLE.sub(lambda m: m.group(1) + contenu + m.group(2), s, count=1)
    s = re.sub(r'(id="restock-count">)[^<]*', lambda m: m.group(1) + n, s, count=1)
    print(f"  restocks : {len(cartes)} vrai(s) restock(s) dans la page, {len(L)} relevé(s) lus")
    return s.replace("</head>", _CSS_RESTOCK + "</head>", 1)


_BANDEAU = re.compile(r'<div style="background:#1a1a1a;[^"]*">\s*<span[^>]*>[^<]*</span>\s*<div><strong[^>]*>Cette paire est epuisee\.</strong>\s*<span[^>]*>[^<]*</span></div>\s*</div>')
_LD = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def sorties_passees(racine):
    """Une date passée ne veut pas dire épuisé : jamais « épuisée » ni rupture sans l'avoir vérifié, et phrases au passé."""
    jour = datetime.date.today().isoformat(); n = b = 0
    for x in json.load(open(os.path.join(racine, "releases_past.json"), encoding="utf-8")) + json.load(open(os.path.join(racine, "releases.json"), encoding="utf-8")):
        p = os.path.join(racine, "sorties", f"{x.get('id')}.html"); d = str(x.get("date") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", d) or d >= jour or not os.path.exists(p):
            continue
        a = s = open(p, encoding="utf-8").read()
        mags = [r for r in x.get("retailers") or [] if r.get("url") and not r.get("raffle")]
        suite = "Il peut rester des tailles : vérifie directement chez les magasins ci-dessus." if mags else "Aucun magasin n'est indiqué pour l'instant."
        s, k = _BANDEAU.subn(lambda _: '<div class="sdf-sortie" style="background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:1.25rem 1.5rem;margin-bottom:1.5rem">'
                             f'<strong>Cette paire est déjà sortie.</strong> <span style="color:var(--muted)">{suite}</span></div>', s); b += k
        s = s.replace("Elle sort le <strong>", "Elle est sortie le <strong>").replace("Elle est disponible chez <strong>", "Elle est proposée chez <strong>")
        s = s.replace(" est officiellement prévue pour le ", " est sortie le ")
        s = s.replace("Retrouvez cette paire chez les retailers officiels listés ci-dessus (BSTN, Nike SNKRS, Footshop, etc.) le jour du drop, ou via leurs systèmes de raffles.",
                      "Les magasins qui ont proposé cette paire sont listés ci-dessus. Vérifie les tailles restantes directement chez eux." if mags else "Aucun magasin n'est indiqué pour cette paire pour l'instant.")

        def donnees(m):
            try:
                o = json.loads(m.group(2))
            except ValueError:
                return m.group(0)
            offres = o.get("offers") if isinstance(o, dict) and o.get("@type") == "Product" else None
            touche = False
            for q in offres if isinstance(offres, list) else [offres]:
                if isinstance(q, dict) and str(q.get("availability", "")).endswith(("OutOfStock", "PreOrder")):
                    del q["availability"]; touche = True
            return m.group(1) + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + m.group(3) if touche else m.group(0)
        s = _LD.sub(donnees, s)
        if s != a:
            open(p, "w", encoding="utf-8").write(s); n += 1
    print(f"  sorties passées : {n} fiche(s) remises au passé, « épuisée » retiré de {b}")


STOCK_VALABLE_H = 36      # au-delà, le relevé n'est plus affiché
_CSS_STOCK = ('<style id="sdf-stock-css">.sdf-stock{margin-bottom:1.25rem}.sdf-stock .retailer{border-color:#137333}.sdf-stock .retailer__name small{display:block;font-family:var(--font-body,inherit);'
              'font-weight:400;font-size:.82rem;letter-spacing:0;text-transform:none;color:var(--muted);margin-top:.15rem}.sdf-stock s{color:var(--muted);font-weight:400;margin-right:.3rem}'
              '.sdf-stock .retailer__price{white-space:nowrap}.sdf-stock details{margin-top:.6rem}.sdf-stock summary{cursor:pointer;font-weight:700;padding:.6rem 0}.sdf-stock p{color:var(--muted);font-size:.85rem;margin-top:.6rem}</style>')
_COMPARATEUR = re.compile(r'<div class="price-comparator">.*?(?=<div class="retailers-section">)', re.S)
_ACHETER = re.compile(r'(<a class="article__buy" href=")[^"]*("[^>]*>)[^<]*(</a>)')


def stock_sur_les_fiches(racine):
    """Fiches des sorties récentes : magasins qui ont encore des tailles (stock.json, écrit par le robot du PC)."""
    p = os.path.join(racine, "stock.json")
    if not os.path.exists(p):
        return
    e = lambda v: html.escape(str(v or ""), quote=True); mtn = datetime.datetime.now(datetime.timezone.utc); n = vieux = 0; cartes = {}
    nb = lambda k, mot: f"{k} {mot}{'s' if k > 1 else ''}"
    for cle, v in (json.load(open(p, encoding="utf-8")).get("paires") or {}).items():
        f = os.path.join(racine, "sorties", os.path.basename(str(cle)) + ".html")
        vu = datetime.datetime.strptime(v["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
        if (mtn - vu).total_seconds() > STOCK_VALABLE_H * 3600:
            vieux += 1; continue
        mags = [m for m in v.get("m") or [] if str(m.get("u", "")).startswith("https://") and m.get("t") and m.get("p")]
        if not mags or not os.path.exists(f):
            continue
        cartes[cle] = {"vu": v["vu"], "m": mags}
        s = open(f, encoding="utf-8").read()
        if 'http-equiv="refresh"' in s or 'class="sdf-stock"' in s:
            continue
        mags.sort(key=lambda m: (m["p"], "2855487" not in m["u"]))      # le moins cher d'abord ; à prix égal, nos partenaires
        prix = lambda m: ("env. " if m.get("c") else "dès " if m.get("v") else "") + _prix(m["p"])
        lignes = []
        for m in mags:
            t = [z.replace("_", " ").replace(".", ",") for z in m["t"].split()]
            tailles = "Taille unique" if t in (["OS"], ["TU"]) else "Tailles EU : " + " · ".join(t[:14]) + (f" + {len(t) - 14}" if len(t) > 14 else "")
            barre = f'<s>{_prix(m["o"])}</s>' if m.get("o") else ""
            lignes.append(f'<a class="retailer" href="{e(m["u"])}" target="_blank" rel="noopener nofollow sponsored"><span class="retailer__name">{e(m["n"])}<small>{e(tailles)}</small></span>'
                          f'<span class="retailer__price">{barre}{prix(m)}</span><span class="retailer__arrow">→</span></a>')
        k = len(lignes) - 5; pl = "s" if k > 1 else ""
        suite = f'<details><summary>Voir {k} autre{pl} magasin{pl}</summary><div class="retailers-list">{"".join(lignes[5:])}</div></details>' if k > 0 else ""
        loc = vu + datetime.timedelta(hours=_decalage(vu))
        bloc = (f'<div class="sdf-stock"><h3 class="retailers-section__title">Encore en stock</h3><div class="retailers-list">{"".join(lignes[:5])}</div>{suite}'
                f'<p>Relevé le {loc:%d/%m} à {loc.hour} h {loc:%M}. Le stock et les prix changent vite : vérifie chez le magasin.</p></div>')
        i = s.find('<section class="article__retailers">')
        if i < 0:       # paire sans magasin enregistré : la section est créée
            i = next((z for z in (s.find('<div class="sdf-sortie"'), s.find('<section class="related">')) if z >= 0), -1)
            if i < 0:
                continue
            s = s[:i] + '<section class="article__retailers"><h2>Où <span>acheter</span></h2></section>' + s[i:]
        j = s.find("</h2>", i) + 5
        reste = _COMPARATEUR.sub("", s[j:], count=1).replace('<h3 class="retailers-section__title">Retail</h3>', '<h3 class="retailers-section__title">Tous les magasins</h3>', 1)
        s = s[:j] + bloc + reste
        dispo = f"Il reste des tailles chez {nb(len(mags), 'magasin')}, à partir de {prix(mags[0]).replace('dès ', '')}."
        for phrase in ("Il peut rester des tailles : vérifie directement chez les magasins ci-dessus.", "Aucun magasin n'est indiqué pour l'instant."):
            s = s.replace(phrase, dispo)
        # Bouton du haut : garde un partenaire s'il a du stock, sinon le moins cher
        b = next((m for m in mags if "2855487" in m["u"]), mags[0])
        s = _ACHETER.sub(lambda z: f'{z.group(1)}{e(b["u"])}{z.group(2)}Acheter chez {e(b["n"])} →{z.group(3)}', s, count=1)
        euros = [m for m in mags if not m.get("c")]

        def donnees(z):
            try:
                o = json.loads(z.group(2))
            except ValueError:
                return z.group(0)
            if not (isinstance(o, dict) and o.get("@type") == "Product" and euros):
                return z.group(0)
            o["offers"] = [{"@type": "Offer", "url": m["u"], "seller": {"@type": "Organization", "name": m["n"]}, "availability": "https://schema.org/InStock",
                            "price": f'{m["p"]:.2f}', "priceCurrency": "EUR"} for m in euros[:10]]
            return z.group(1) + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + z.group(3)
        s = _LD.sub(donnees, s).replace("</head>", _CSS_STOCK + "</head>", 1)
        open(f, "w", encoding="utf-8").write(s); n += 1
    # Cartes de l'accueil et de la page Sorties
    js = os.path.join(racine, "assets", "js", "stock-cartes.js")
    if os.path.exists(js):
        c = {}
        for cle, v in cartes.items():
            b = min(v["m"], key=lambda m: m["p"]); vu = datetime.datetime.strptime(v["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
            c[cle] = [b["n"], b["p"], b.get("c", 0), len(v["m"]), len({t for m in v["m"] for t in m["t"].split()}), int(vu.timestamp() // 3600)]
        lignes = open(js, encoding="utf-8").read().split("\n")
        if lignes[0].startswith("window.SDF_STOCK="):
            lignes[0] = "window.SDF_STOCK=" + json.dumps(c, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
            open(js, "w", encoding="utf-8").write("\n".join(lignes))
    print(f"  stock : {n} fiche(s) avec des tailles disponibles, {vieux} relevé(s) trop ancien(s) ignoré(s)")


_LIGNE = re.compile(r'<a class="retailer" href="([^"]*)"[^>]*>.*?</a>', re.S)
_CSS_FINI = ('<style id="sdf-fini-css">.retailer__etat{font-size:.85rem;color:var(--muted);white-space:nowrap}.retailer--fini{opacity:.65}.retailer--fini:hover{transform:none;box-shadow:none;border-color:var(--border)}'
             '.retailers-section details{margin-top:.6rem}.retailers-section summary{cursor:pointer;font-weight:700;padding:.6rem 0}</style>')


_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS_FR = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def _en_clair(d):
    z = datetime.date.fromisoformat(d); return f"{_JOURS[z.weekday()]} {'1er' if z.day == 1 else z.day} {_MOIS_FR[z.month - 1]}"


def sans_miroir(racine):
    """Les cartes ne retournent plus les photos : les logos et les textes se lisent à l'endroit, comme sur les fiches."""
    n = 0
    for dossier, _, noms in os.walk(racine):
        if any(z in dossier.split(os.sep) for z in (".git", "sorties", "images", "node_modules", "_site")):
            continue
        for nom in noms:
            if nom.endswith((".html", ".css")):
                p = os.path.join(dossier, nom); s = open(p, encoding="utf-8", errors="surrogateescape").read()
                t = s.replace("transform:scaleX(-1) scale(", "transform:scale(").replace("transform:scaleX(-1)", "transform:none")
                if t != s:
                    open(p, "w", encoding="utf-8", errors="surrogateescape").write(t); n += 1
    print(f"  photos en miroir : {n} fichier(s) corrigé(s)")


def _site(u):
    """Site du magasin derrière un lien, même affilié : « bstn.com »."""
    from urllib.parse import unquote, urlparse
    u = html.unescape(str(u or "")); m = re.search(r"[?&](?:ued|p)=([^&]+)", u) if "awin1.com" in u else None
    h = urlparse(unquote(m.group(1)) if m else u).netloc.lower()
    return re.sub(r"^(www|fr|eu|en)\.", "", h)


def _releve(racine):
    """({paire: sites avec des tailles}, sites vraiment suivis) d'après le relevé de stock encore valable."""
    p = os.path.join(racine, "stock.json"); mtn = datetime.datetime.now(datetime.timezone.utc); lus, nb = {}, {}
    if os.path.exists(p):
        for k, v in (json.load(open(p, encoding="utf-8")).get("paires") or {}).items():
            vu = datetime.datetime.strptime(v["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
            if (mtn - vu).total_seconds() <= STOCK_VALABLE_H * 3600:
                lus[k] = {_site(m.get("u")) for m in v.get("m") or []}
                for h in lus[k]:
                    nb[h] = nb.get(h, 0) + 1
    # Moins de 20 paires : suivi trop partiel. Snipes et Solebox : lien français pas toujours connu, donc stock parfois écarté.
    return lus, {h for h, n in nb.items() if n >= 20 and h not in ("snipes.com", "solebox.com")}


def _suivi(nom, site, url, sites):
    """Peut-on dire qu'aucune taille n'a été trouvée ? Pas pour une page d'accueil, SNKRS ou un site étranger (écartés du relevé)."""
    if site not in sites or _ACCUEIL.search(url) or re.search("confirmed|snkrs", nom, re.I):
        return False
    return not (site == "nike.com" and "/fr/t/" not in url or site.startswith(("adidas.", "newbalance.")) and not site.endswith(".fr"))


_ACCUEIL = re.compile(r"^https?://[^/]+/?(?:[a-z]{2}(?:[-_][a-z]{2})?/?)?(?:[?#].*)?$", re.I)


def magasins_a_jour(racine):
    """Paires déjà sorties : un lien Nike mort (liens_morts.json, écrit par le robot du PC) n'est plus cliquable, et le prix de sortie
    n'est plus affiché comme le prix actuel d'un magasin dont le stock n'a pas été relevé. On ne dit jamais « épuisé »."""
    p = os.path.join(racine, "liens_morts.json"); jour = datetime.date.today().isoformat()
    morts = set((json.load(open(p, encoding="utf-8")).get("liens") or {})) if os.path.exists(p) else set()
    simple = lambda v: "nike" if (z := re.sub(r"[^a-z0-9]", "", html.unescape(v).lower())).startswith("nike") else z
    n = finis = boutons = sans = replies = 0; lus, sites = _releve(racine)
    for x in json.load(open(os.path.join(racine, "releases_past.json"), encoding="utf-8")) + json.load(open(os.path.join(racine, "releases.json"), encoding="utf-8")):
        f = os.path.join(racine, "sorties", f"{x.get('id')}.html"); d = str(x.get("date") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", d) or d >= jour or not os.path.exists(f):
            continue
        s = open(f, encoding="utf-8").read(); i = s.find('<section class="article__retailers">'); j = s.find("</section>", i)
        if i < 0 or j < 0 or 'id="sdf-fini-css"' in s or 'http-equiv="refresh"' in s:
            continue
        sec = s[i:j]; k = sec.find('<div class="retailers-section">')
        if k < 0:
            continue
        haut, bas = sec[:k], sec[k:]; en_stock = 'class="sdf-stock"' in haut
        deja = {simple(z) for z in re.findall(r'<span class="retailer__name">([^<]*)', haut)}
        # Premier bloc = magasins au prix de sortie ; les blocs suivants (raffles, revente) ne changent pas
        fin = bas.find('<div class="retailers-section">', 5); fin = len(bas) if fin < 0 else fin
        bloc, suite = bas[:fin], bas[fin:]
        if "retailer__badge--raffle" in bloc or "retailer__badge--resell" in bloc:
            continue
        venir = {html.escape(q["url"]): str(q["date"])[:10] for q in x.get("retailers") or [] if q.get("url") and re.fullmatch(r"\d{4}-\d\d-\d\d", str(q.get("date") or "")[:10]) and str(q["date"])[:10] >= jour}
        ouverts, vides, fermes, prochaines = [], [], [], []; ici = lus.get(x.get("id"), set())
        for m in _LIGNE.finditer(bloc):
            nom = re.search(r'<span class="retailer__name">([^<]*)', m[0])
            if not nom or simple(nom[1]) in deja or en_stock and _site(m[1]) in ici and _site(m[1]) != "nike.com":       # déjà dans « Encore en stock » avec son vrai prix
                continue
            quand = venir.get(html.escape(html.unescape(m[1])))
            if quand:       # une autre vente est annoncée pour cette paire déjà sortie
                ligne = re.sub(r'<span class="retailer__badge[^>]*>[^<]*</span>', f'<span class="retailer__etat">Vente {_en_clair(quand)}</span>', m[0]); prochaines.append((quand, nom[1], m[1], ligne)); continue
            if html.unescape(m[1]) in morts:
                fermes.append(f'<div class="retailer retailer--fini"><span class="retailer__name">{nom[1]}</span><span class="retailer__etat">Drop terminé</span></div>'); finis += 1
            else:
                ligne = re.sub(r'<span class="retailer__price">[^<]*</span>', "", m[0]); vide = x.get("id") in lus and _suivi(nom[1], _site(m[1]), html.unescape(m[1]), sites)
                ligne = re.sub(r'<span class="retailer__badge[^>]*>[^<]*</span>', f'<span class="retailer__etat">{"Aucune taille au dernier relevé" if vide else "Voir sur le site"}</span>', ligne)
                (vides if vide else ouverts).append((nom[1], m[1], ligne)); sans += vide
        prochaines.sort(); lignes = [z[3] for z in prochaines] + [z[2] for z in ouverts + vides] + fermes; titre = "Autres magasins" if en_stock else "Magasins de la sortie"
        q = len(lignes) - 5; pl = "s" if q > 1 else ""
        plus = f'<details><summary>Voir {q} autre{pl} magasin{pl}</summary><div class="retailers-list">{"".join(lignes[5:])}</div></details>' if q > 0 else ""
        bloc = f'<div class="retailers-section"><h3 class="retailers-section__title">{titre}</h3><div class="retailers-list">{"".join(lignes[:5])}</div>{plus}</div>' if lignes else ""
        if lignes and not prochaines and haut.count('<span class="retailer__name">') >= 3:       # assez de magasins avec du stock : les autres sont repliés
            bloc = f'<div class="retailers-section"><details><summary>Voir {len(lignes)} autre{"s" if len(lignes) > 1 else ""} magasin{"s" if len(lignes) > 1 else ""} de la sortie</summary><div class="retailers-list">{"".join(lignes)}</div></details></div>'; replies += 1
        s = s[:i] + (haut if en_stock else _COMPARATEUR.sub("", sec[:k] + '<div class="retailers-section">', count=1)[:-len('<div class="retailers-section">')]) + bloc + suite + s[j:]
        s = s.replace("Elle est proposée chez <strong>", "Elle a été proposée chez <strong>", 1)
        ouverts += vides
        if not en_stock:
            bon = next((z for z in ouverts if len(re.sub(r"https?://[^/]+/(?:fr/?)?", "", z[1])) > 8), None) or (ouverts[0] if ouverts else None)
            if prochaines:
                z0 = prochaines[0]; s = _ACHETER.sub(lambda z: f"{z.group(1)}{z0[2]}{z.group(2)}Vente {_en_clair(z0[0])} chez {z0[1]} →{z.group(3)}", s, count=1)
            elif bon:
                s = _ACHETER.sub(lambda z: f"{z.group(1)}{bon[1]}{z.group(2)}Voir chez {bon[0]} →{z.group(3)}", s, count=1)
            elif "retailer__badge--" not in suite:
                s, b = re.subn(r'\s*<a class="article__buy"[^>]*>[^<]*</a>', "", s, count=1); boutons += b
                s = s.replace("Il peut rester des tailles : vérifie directement chez les magasins ci-dessus.", "Le lien de vente n'existe plus chez les magasins indiqués.")
                s = s.replace("Vérifie les tailles restantes directement chez eux.", "Leur lien de vente n'existe plus.")

            def donnees(z):
                try:
                    o = json.loads(z.group(2))
                except ValueError:
                    return z.group(0)
                if not (isinstance(o, dict) and o.get("@type") == "Product" and isinstance(o.get("offers"), list)):
                    return z.group(0)
                o["offers"] = [q for q in o["offers"] if q.get("url") not in morts]
                if not o["offers"]:
                    del o["offers"]
                return z.group(1) + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + z.group(3)
            s = _LD.sub(donnees, s)
        if prochaines:
            s = s.replace("Cette paire est déjà sortie.</strong>", f"Cette paire est déjà sortie.</strong> Prochaine vente : {_en_clair(prochaines[0][0])} chez {prochaines[0][1]}.", 1)
            if "Prochaine vente :" not in s:
                s = s.replace('<section class="article__retailers"><h2>Où <span>acheter</span></h2>', f'<section class="article__retailers"><h2>Où <span>acheter</span></h2><p style="margin:0 0 1rem"><strong>Prochaine vente : {_en_clair(prochaines[0][0])} chez {prochaines[0][1]}.</strong></p>', 1)
        s = s.replace("</head>", _CSS_FINI + "</head>", 1); open(f, "w", encoding="utf-8").write(s); n += 1
    print(f"  magasins : {n} fiche(s) mises à jour, {finis} lien(s) mort(s) neutralisé(s), {boutons} bouton(s) sans lien valable retiré(s), {sans} magasin(s) sans taille au relevé, {replies} liste(s) repliée(s)")


def cartes_a_jour(racine):
    """Boutons des cartes (accueil, sorties, calendrier…) : liens morts et offres en stock écrits en tête de sdf-hide.js."""
    js = os.path.join(racine, "assets", "js", "sdf-hide.js"); lignes = open(js, encoding="utf-8").read().split("\n")
    if not lignes[0].startswith("window.SDF_MORTS="):
        return
    lire = lambda f: json.load(open(os.path.join(racine, f), encoding="utf-8")) if os.path.exists(os.path.join(racine, f)) else {}
    morts = {u: 1 for u in lire("liens_morts.json").get("liens") or {}}; stock = lire("stock.json").get("paires") or {}
    limite = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
    ids = {x.get("id") for x in lire("releases.json")} | {x.get("id") for x in lire("weekly_data.json").get("drops") or []} | {x.get("id") for x in lire("releases_past.json") if str(x.get("date") or "") >= limite}
    offres = {}
    for i in sorted(z for z in ids if z in stock):
        vu = datetime.datetime.strptime(stock[i]["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
        mags = sorted((m for m in stock[i].get("m") or [] if str(m.get("u", "")).startswith("https://") and m.get("t") and m.get("p")), key=lambda m: (m["p"], "2855487" not in m["u"]))
        if mags:
            offres[i] = [int(vu.timestamp() // 3600)] + [[m["n"], m["u"], ("env. " if m.get("c") else "dès " if m.get("v") else "") + _prix(m["p"])] for m in mags[:4]]
    ecrire = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    lignes[0] = f"window.SDF_MORTS={ecrire(morts)};window.SDF_OFFRES={ecrire(offres)};"; open(js, "w", encoding="utf-8").write("\n".join(lignes))
    print(f"  cartes : {len(morts)} lien(s) mort(s) écarté(s), {len(offres)} paire(s) avec leurs magasins en stock")


def _decalage(d):
    """Heure de Paris : +2 h de fin mars à fin octobre, +1 h sinon."""
    fin = lambda mois: max(datetime.datetime(d.year, mois, j, 1, tzinfo=datetime.timezone.utc) for j in range(25, 32)
                           if datetime.date(d.year, mois, j).weekday() == 6)
    return 2 if fin(3) <= d < fin(10) else 1



_LIEN_RESTOCKS = re.compile(r'(<a href="/restocks\.html"( class="(?:hbtn hbtn--solid|sdu-b)[^"]*")>Restocks</a>)')


def page_en_stock(racine):
    """Page « Sneakers encore en stock » : toutes les paires de stock.json, écrites dans la page, avec filtres par taille, marque et promo."""
    page = os.path.join(racine, "en-stock.html")
    if not os.path.exists(page):
        return
    s = open(page, encoding="utf-8").read()
    if "<!-- STOCK -->" not in s:
        return
    e = lambda v: html.escape(str(v or ""), quote=True); mtn = datetime.datetime.now(datetime.timezone.utc)
    lire = lambda f: json.load(open(os.path.join(racine, f), encoding="utf-8"))
    paires = {x["id"]: x for f in ("releases_past.json", "releases.json") for x in lire(f)}
    NOMS = {"jordan": "Jordan", "nike": "Nike", "adidas": "Adidas", "new balance": "New Balance", "asics": "ASICS"}
    cartes, tailles, marques, dernier = [], set(), {}, None
    stock = lire("stock.json").get("paires") or {} if os.path.exists(os.path.join(racine, "stock.json")) else {}
    for cle, v in stock.items():
        x = paires.get(cle); vu = datetime.datetime.strptime(v["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)
        photo = (x or {}).get("image_url") or ""
        if not x or (mtn - vu).total_seconds() > STOCK_VALABLE_H * 3600 or not os.path.exists(os.path.join(racine, "sorties", cle + ".html")):
            continue
        if not photo or (photo.startswith("/") and not os.path.exists(os.path.join(racine, photo.lstrip("/").split("?")[0]))):
            continue
        try:
            retail = float(re.search(r"\d+(?:[.,]\d+)?", str(x.get("price"))).group(0).replace(",", "."))
        except AttributeError:
            retail = 0
        o = [[m["n"], m["p"], m.get("o") or (retail if retail > m["p"] else 0), m.get("c", 0), m["t"].replace("_", " ")] for m in v["m"]]
        if not o:
            continue
        dernier = max(dernier or vu, vu)
        t = sorted({z for m in o for z in m[4].split() if re.fullmatch(r"\d{2}(?:\.\d)?", z)}, key=float); tailles |= set(t)
        g = _groupe(x); g = NOMS.get(g, g.title()); marques[g] = marques.get(g, 0) + 1
        y = min(o, key=lambda m: m[1]); r = round(100 - 100 * y[1] / y[2]) if y[2] > y[1] else 0
        fr = lambda z: z.replace(".", ",")
        dispo = (f"{len(t)} tailles, du {fr(t[0])} au {fr(t[-1])}" if len(t) > 1 else f"Taille {fr(t[0])}") if t else "Voir les tailles"
        cartes.append((str(x.get("date") or ""), f'<a class="es-carte" href="/sorties/{e(cle)}.html#acheter" data-m="{e(g)}" data-o="{e(json.dumps(o, ensure_ascii=False, separators=(",", ":")))}">'
                      f'<span class="es-remise"{"" if r >= 5 else " hidden"}>-{r} %</span><div class="es-photo"><img src="{e(photo)}" alt="{e(x.get("title"))}" loading="lazy" width="300" height="300"></div>'
                      f'<div class="es-corps"><h2>{e(x.get("title"))}</h2><div class="es-prix">{"env. " if y[3] else ""}{_prix(y[1])}{f"<s>{_prix(y[2])}</s>" if r >= 5 else ""}</div>'
                      f'<div class="es-t">{dispo}</div><div class="es-m">{f"{len(o)} magasins" if len(o) > 1 else e(o[0][0])}</div></div></a>'))
    if cartes:
        loc = dernier + datetime.timedelta(hours=_decalage(dernier)); vu = f"relevé le {loc:%d/%m} à {loc.hour} h {loc:%M}"
        opt = lambda l: "".join(f'<option value="{e(a)}">{e(b)}</option>' for a, b in l)
        bloc = ('<div class="es-f"><label>Ta taille (EU)<select id="es-taille"><option value="">Toutes</option>' + opt((z, z.replace(".", ",")) for z in sorted(tailles, key=float))
                + '</select></label><label>Marque<select id="es-marque"><option value="">Toutes</option>' + opt((k, f"{k} ({n})") for k, n in sorted(marques.items(), key=lambda z: (-z[1], z[0])))
                + '</select></label><label>Trier par<select id="es-tri"><option value="">Plus récentes</option><option value="prix">Prix croissant</option><option value="remise">Plus grosses remises</option></select></label>'
                '<label class="es-promo"><input type="checkbox" id="es-promo">En promo seulement</label></div>'
                f'<div class="es-grille" id="es-grille" data-vu="{vu}">' + "".join(c for _, c in sorted(cartes, key=lambda z: z[0], reverse=True))
                + '<p class="es-vide" id="es-vide" hidden>Aucune paire ne correspond. Essaie une autre taille ou enlève un filtre.</p></div><button type="button" class="es-plus" id="es-plus" hidden>Voir plus de paires</button>')
        s = re.sub(r'(id="es-compte"[^>]*>)[^<]*', lambda m: f"{m.group(1)}{len(cartes)} paires · {vu}", s, count=1)
    else:
        bloc = '<p class="es-vide">Le stock est en cours de mise à jour. Reviens un peu plus tard, ou regarde les <a href="/sorties.html" style="text-decoration:underline">prochaines sorties</a>.</p>'
        s = s.replace('<meta name="robots" content="index,follow">', '<meta name="robots" content="noindex,follow">')
    open(page, "w", encoding="utf-8").write(s.replace("<!-- STOCK -->", bloc, 1))
    # Liens vers la page : menus, accueil et fiches
    n = 0
    for dp, dns, fns in os.walk(racine):
        dns[:] = [d for d in dns if d not in SKIP]
        for f in fns:
            p = os.path.join(dp, f)
            if not f.endswith(".html"):
                continue
            a = h = open(p, encoding="utf-8").read()
            if 'href="/en-stock.html"' in h.split("<main")[0]:
                continue
            h = _LIEN_RESTOCKS.sub(r'<a href="/en-stock.html"\2>En stock</a>\1', h)
            if h != a and p != os.path.join(racine, "index.html"):
                # Tablette : un bouton de plus, deux de moins. Téléphone (menu masqué) : un bandeau sous l'en-tête.
                bande = f'<a href="/en-stock.html" class="es-bande">👟 {len(cartes)} paires encore en stock : trouve ta taille →</a>' if cartes and p != page and h.count("</header>") == 1 else ""
                h = h.replace("</header>", "</header>" + bande, 1)
                h = h.replace("</head>", '<style>.es-bande{display:none}@media(max-width:640px){.es-bande{display:block;background:#137333;color:#fff;text-align:center;font-family:var(--font-cond,sans-serif);font-weight:700;font-size:.95rem;padding:.7rem 1rem;text-decoration:none}}'
                              '@media(max-width:940px){.sdu-nav a[href="/blog/"],.sdu-nav a[href="/restocks.html"],.header__nav a[href="/toutes-les-sorties.html"],.header__nav a[href="/restocks.html"].hbtn--hide-sm{display:none}}</style></head>', 1)
            if p == os.path.join(racine, "index.html") and cartes:
                h = h.replace('class="btn-primary">⚡ Drops de la semaine</a>', f'class="btn-primary">⚡ Drops de la semaine</a>\n        <a href="/en-stock.html" class="btn-primary">👟 {len(cartes)} paires en stock</a>', 1)
            if 'class="sdf-stock"' in h:
                h = h.replace('<section class="article__retailers">', '<section class="article__retailers" id="acheter" style="scroll-margin-top:70px">', 1)
                h = h.replace("vérifie chez le magasin.</p></div>", 'vérifie chez le magasin. <a href="/en-stock.html" style="text-decoration:underline">Voir toutes les sneakers en stock</a></p></div>', 1)
            if h != a:
                open(p, "w", encoding="utf-8").write(h); n += 1
    print(f"  page en stock : {len(cartes)} paire(s), lien ajouté sur {n} page(s)")



def prix_propres(racine):
    """« 159.99€ » → 159.99 dans la copie mise en ligne : évite l'affichage « 159.99€ € »."""
    for f in ("releases.json", "releases_past.json"):
        p = os.path.join(racine, f); L = json.load(open(p, encoding="utf-8")); n = 0
        for x in L:
            m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(?:€|EUR)\s*", x["price"]) if isinstance(x.get("price"), str) else None
            if m:
                v = float(m.group(1).replace(",", ".")); x["price"] = int(v) if v == int(v) else v; n += 1
        if n:
            json.dump(L, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2); print(f"  prix : {n} remis au propre dans {f}")
    p = os.path.join(racine, "index.html"); s = open(p, encoding="utf-8").read()      # la recherche de l'accueil lit les données brutes
    t = s.replace("r.price ? r.price + ' €' : ''", "r.price ? String(r.price).replace(/ *(€|EUR)/g, '') + ' €' : ''")
    if t != s:
        open(p, "w", encoding="utf-8").write(t)


def sans_offre(racine):
    """Google refuse une fiche produit sans prix ni avis : le bloc est retiré tant qu'aucune offre n'est connue (la fiche reste visible)."""
    n = 0; dossier = os.path.join(racine, "sorties")

    def bloc(z):
        try:
            o = json.loads(z.group(2))
        except ValueError:
            return z.group(0)
        vide = isinstance(o, dict) and o.get("@type") == "Product" and not any(o.get(k) for k in ("offers", "review", "aggregateRating"))
        return "" if vide else z.group(0)
    for f in os.listdir(dossier):
        if f.endswith(".html"):
            p = os.path.join(dossier, f); a = open(p, encoding="utf-8").read(); s = _LD.sub(bloc, a)
            if s != a:
                open(p, "w", encoding="utf-8").write(s); n += 1
    print(f"  données Google : {n} bloc(s) produit sans offre retiré(s)")


def pages_communes(racine):
    try:
        prix_propres(racine)
    except Exception as e:
        print(f"  prix : non corrigés ({type(e).__name__} {e})")
    try:
        sorties_passees(racine)
    except Exception as e:
        print(f"  sorties passées : non corrigées ({type(e).__name__} {e})")
    try:
        stock_sur_les_fiches(racine)
    except Exception as e:
        print(f"  stock : non affiché ({type(e).__name__} {e})")
    try:
        sans_miroir(racine)
    except Exception as e:
        print(f"  photos en miroir : non corrigées ({type(e).__name__} {e})")
    try:
        magasins_a_jour(racine)
    except Exception as e:
        print(f"  magasins : non mis à jour ({type(e).__name__} {e})")
    try:
        sans_offre(racine)
    except Exception as e:
        print(f"  données Google : non corrigées ({type(e).__name__} {e})")
    try:
        cartes_a_jour(racine)
    except Exception as e:
        print(f"  cartes : non mises à jour ({type(e).__name__} {e})")
    try:
        page_en_stock(racine)
    except Exception as e:
        print(f"  page en stock : non remplie ({type(e).__name__} {e})")
    try:
        paires_similaires(racine)
    except Exception as e:      # la mise en ligne continue avec les anciennes cartes
        print(f"  paires similaires : non refaites ({type(e).__name__} {e})")
    n = {"pages": 0, "analytics": 0, "skimlinks": 0, "liens": 0, "images": 0, "polices": 0, "zones": 0}
    js = os.path.join(racine, "assets", "js", "site-commun.js")
    v = hashlib.md5(open(js, "rb").read()).hexdigest()[:8]
    balise = f'{STYLE}<script src="/assets/js/site-commun.js?v={v}" defer></script>\n'
    tailles = {}
    polices = all(os.path.exists(os.path.join(racine, "assets", "fonts", x)) for x in re.findall(r"/assets/fonts/([\w.-]+)", POLICES))
    css = os.path.join(racine, "assets", "css", "shared.css")
    if polices and os.path.exists(css):
        a = open(css, encoding="utf-8").read(); s = _FAM.sub(r"'\1','\1 Attente',", a)
        if s != a:
            open(css, "w", encoding="utf-8").write(s)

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
            if f == "restocks.html" and dp == racine:
                try:
                    s = restocks_dans_la_page(racine, s)
                except Exception as err:
                    print(f"  restocks : page laissée telle quelle ({type(err).__name__} {err})")
            s, k = _GA.subn("", s); n["analytics"] += k
            s, k = _SKIM.subn("", s); n["skimlinks"] += k
            parts = _BLOCS.split(s)
            for i in range(0, len(parts), 2):
                b = parts[i]
                n["liens"] += sum("sponsored" not in x for x in _LIEN.findall(b))
                parts[i] = _IMG.sub(img, _LIEN.sub(_rel, b))
            s = "".join(parts)
            if polices and "fonts.googleapis.com" in s and 'id="sdf-polices"' not in s:
                s = _GF.sub("", s)
                s = re.sub(r"(<head[^>]*>(?:\s*<meta charset[^>]*>)?)", lambda m: m.group(1) + "\n" + POLICES, s, count=1, flags=re.I)
                n["polices"] += 1
            if 'id="sdf-polices"' in s:
                s = _FAM.sub(r"'\1','\1 Attente',", s)
            if "<main" not in s and 'role="main"' not in s and s.count("</header>") == 1 and s.count("<footer") == 1:
                s = s.replace("</header>", "</header>\n<main>", 1).replace("<footer", "</main>\n<footer", 1); n["zones"] += 1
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
                           "Vous pouvez changer d'avis à tout moment avec le lien « Gérer les cookies » en bas de chaque page. Votre choix est conservé 6 mois, puis la question vous est reposée.</p>", s, count=1, flags=re.S)
                if polices:
                    s = re.sub(r"\s*<li><strong>Google Fonts</strong>.*?</li>", "", s, count=1, flags=re.S)
            if s != a:
                open(p, "w", encoding="utf-8").write(s); n["pages"] += 1
    print(f"  pages communes : {n['pages']} page(s), Analytics direct retiré {n['analytics']}, Skimlinks retiré {n['skimlinks']}, "
          f"liens affiliés signalés {n['liens']}, tailles de photos {n['images']}, polices du site {n['polices']}, zones principales {n['zones']}")
    try:
        sys.path.insert(0, os.path.join(racine, "scripts"))
        from finitions import finitions
        finitions(racine)
    except Exception as err:
        print(f"  finitions : non appliquées ({type(err).__name__} {err})")


if __name__ == "__main__":
    pages_communes(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "."))
