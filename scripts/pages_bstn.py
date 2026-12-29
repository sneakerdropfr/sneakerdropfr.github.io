"""Pages BSTN (bstn-deals.html et bstn-promos.html) : le serveur les écrit chaque jour vers midi, ce script les met à la présentation du site
au moment de la mise en ligne. Les paires, les prix et les liens restent ceux du serveur. Au moindre doute, la page du serveur est gardée telle quelle."""
import html, json, os, re, sys

PAGES = {
    "bstn-deals.html": {
        "titre": "Promos Nike et Jordan chez BSTN | SneakerDropFR",
        "descr": "Les Nike et Air Jordan à prix réduit chez BSTN : prix actuels, remises et liens directs. Mis à jour chaque jour.",
        "label": "BSTN", "h1": "Promos Nike et Jordan <span>chez BSTN</span>",
        "sous": "Des Nike et des Jordan à prix réduit chez BSTN, un magasin officiel. Les plus grosses remises sont en premier.",
        "note": "La remise est calculée sur le prix de sortie de la paire. Quand on ne le connaît pas de façon sûre, seul le prix actuel est affiché.",
        "autre": ("/bstn-promos.html", "la sélection Nike et Jordan chez BSTN")},
    "bstn-promos.html": {
        "titre": "Sélection Nike et Jordan chez BSTN | SneakerDropFR",
        "descr": "Une sélection de Nike et d'Air Jordan vendues chez BSTN : prix actuels et liens directs. Mise à jour chaque jour.",
        "label": "BSTN", "h1": "Nike et Jordan <span>chez BSTN</span>",
        "sous": "Une sélection de Nike et de Jordan vendues chez BSTN, un magasin officiel. La plupart sont au prix normal.",
        "note": "Si une paire est en promo, la remise est affichée sur sa photo. Elle est calculée sur le prix de sortie de la paire.",
        "autre": ("/bstn-deals.html", "les promos Nike et Jordan chez BSTN")},
}
# Le flux contient parfois autre chose que des chaussures (lunettes, vêtements, sacs)
AUTRES = re.compile(r"\b(limitless|shield|sunglass(?:es)?|eyewear|lunettes?|t-?shirts?|tees?|hoodies?|sweat\w*|jackets?|pants?|shorts?|jersey|socks?|beanies?|hats?|backpacks?|bags?|gloves?)\b", re.I)
_e = lambda v: html.escape(str(v or ""), quote=True)
_eur = lambda x: (f"{x:.2f}".replace(".", ",") if x % 1 else str(int(x))) + " €"


def _paires(racine):
    """Fiches du site par référence."""
    r = {}
    for f in ("releases_past.json", "releases.json"):
        for x in json.load(open(os.path.join(racine, f), encoding="utf-8")):
            if x.get("sku"):
                r[str(x["sku"]).upper()] = x
    return r


def _carte(bloc, fiches, racine):
    nom, prix = re.search(r"<h3>(.*?)</h3>", bloc, re.S), re.search(r'class="price">\s*(?:EUR|€)?\s*(\d+(?:[.,]\d+)?)', bloc)
    lien, photo = re.search(r'<a href="(https://[^"]+)"', bloc), re.search(r'<img src="(https://[^"]+)"', bloc)
    if not (nom and prix and lien and photo):
        return None
    nom = html.unescape(nom.group(1)).strip(); p = float(prix.group(1).replace(",", ".")); photo = html.unescape(photo.group(1))
    if p <= 0:
        return None
    ref = re.search(r"%2F([A-Z0-9]{5,10}-[A-Z0-9]{2,4})%2F", photo); ref = ref.group(1) if ref else ""
    x = fiches.get(ref) or {}; sortie = 0
    m = re.search(r"\d+(?:[.,]\d+)?", str(x.get("price") or ""))
    if m:
        sortie = float(m.group(0).replace(",", "."))
    r = round(100 - 100 * p / sortie) if sortie > p else 0
    nom = x.get("title") or (nom.title().replace("Wmns", "WMNS").replace("Og", "OG").replace(" Sp", " SP").replace("'S ", "'s ") if nom.isupper() else nom)
    if ref and os.path.exists(os.path.join(racine, "images", ref + ".webp")):
        photo = f"/images/{ref}.webp"
    fiche = f'/sorties/{x["id"]}.html' if x.get("id") and os.path.exists(os.path.join(racine, "sorties", f'{x["id"]}.html')) else ""
    url = _e(html.unescape(lien.group(1)))
    return r, (f'<article class="es-carte">' + (f'<span class="es-remise">-{r} %</span>' if r >= 5 else "") +
               f'<a class="es-photo" href="{url}" target="_blank" rel="nofollow sponsored noopener" tabindex="-1" aria-hidden="true"><img src="{_e(photo)}" alt="{_e(nom)}" width="400" height="400" loading="lazy" decoding="async"></a>'
               f'<div class="es-corps"><h2>{_e(nom)}</h2><span class="es-prix">{_eur(p)}' + (f"<s>{_eur(sortie)}</s>" if r >= 5 else "") + "</span>" +
               (f'<span class="es-t">{_e(ref)}</span>' if ref else "") +
               f'<span class="es-m bs-liens"><a class="bs-voir" href="{url}" target="_blank" rel="nofollow sponsored noopener" aria-label="Voir {_e(nom)} chez BSTN">Voir chez BSTN</a>' +
               (f'<a class="bs-fiche" href="{_e(fiche)}">Tailles et autres magasins</a>' if fiche else "") + "</span></div></article>")


CSS = """    .bs-liens{display:flex;flex-direction:column;gap:.35rem}
    .bs-voir{display:flex;align-items:center;justify-content:center;min-height:44px;border-radius:8px;background:#D81E1E;color:#fff;font-weight:900;letter-spacing:.04em;text-transform:uppercase}
    .bs-voir,[data-theme="dark"] .bs-voir{color:#fff!important}
    .bs-voir:hover{background:#b31515}
    .bs-fiche{display:flex;align-items:center;justify-content:center;min-height:44px;color:var(--text);text-decoration:underline;text-align:center;line-height:1.2}
"""


def pages_bstn(racine):
    modele = open(os.path.join(racine, "en-stock.html"), encoding="utf-8").read(); fiches = _paires(racine)
    for f, t in PAGES.items():
        chemin = os.path.join(racine, f)
        if not os.path.exists(chemin):
            continue
        s = open(chemin, encoding="utf-8").read()
        if "es-grille" in s:
            continue
        blocs = [b for b in re.split(r'<div class="card">', s)[1:] if not AUTRES.search(re.sub(r"\s'.*|&quot;.*|\".*", "", (re.search(r"<h3>(.*?)</h3>", b, re.S) or ["", ""])[1]))]
        cartes = [c for c in (_carte(b, fiches, racine) for b in blocs) if c]
        if not cartes or len(cartes) < 0.8 * len(blocs):      # une paire illisible est sautée ; trop, et la page reste comme avant
            print(f"  {f} : laissée telle quelle ({len(cartes)} paires lues sur {len(blocs)})"); continue
        if f == "bstn-deals.html":
            cartes.sort(key=lambda c: -c[0])
        url = f"https://sneakerdropfr.fr/{f}"; court = t["titre"].split(" | ")[0]; p = modele
        def pose(motif, texte):
            nonlocal p
            p, k = re.subn(motif, lambda m: m.group(1) + texte + m.group(2), p, count=1, flags=re.S)
            if k != 1:
                raise ValueError(f"modèle changé : {motif[:40]}")
        pose(r"(<title>).*?(</title>)", _e(t["titre"])); pose(r'(<meta name="description" content=")[^"]*(")', _e(t["descr"]))
        pose(r'(<link rel="canonical" href=")[^"]*(")', url); pose(r'(<meta property="og:url" content=")[^"]*(")', url)
        pose(r'(<meta property="og:title" content=")[^"]*(")', _e(court)); pose(r'(<meta property="og:description" content=")[^"]*(")', _e(t["descr"]))
        pose(r"()(  </style>)", CSS)
        n = len(cartes); lien, texte = t["autre"]
        pose(r'(<main class="page-wrap">\s*<div class="container">).*?(\s*<div class="page-cta">)', f"""
      <div class="page-hero">
        <div class="page-hero__label">{t['label']}</div>
        <h1 class="page-hero__title">{t['h1']}</h1>
        <p class="page-hero__sub">{_e(t['sous'])}</p>
        <span class="page-hero__count">{n} paire{'s' if n > 1 else ''}</span>
      </div>
      <div class="es-grille">{''.join(c for _, c in cartes)}</div>
      <section style="margin-top:2.5rem;max-width:760px">
        <p style="color:var(--muted);margin-bottom:.7rem">{_e(t['note'])} Les prix sont relevés une fois par jour et peuvent changer entre-temps : seul celui affiché chez BSTN compte. Les frais de port ne sont pas compris.</p>
        <p style="color:var(--muted)">À voir aussi : <a href="{lien}" style="text-decoration:underline">{_e(texte)}</a>, les <a href="/en-stock.html" style="text-decoration:underline">sneakers encore en stock</a> et les <a href="/code-promo-bstn.html" style="text-decoration:underline">codes promo BSTN</a>.</p>
      </section>
""")
        i, j = p.rfind("<script>\n  (function(){\n    var g=document.getElementById('es-grille')"), p.rfind("</script>")
        if i < 0 or j < i:
            raise ValueError("modèle changé : script")
        p = p[:i] + p[j + 9:]
        open(chemin, "w", encoding="utf-8").write(p); print(f"  {f} : {n} paires, {sum(c[0] >= 5 for c in cartes)} remises")
    # Ces deux pages n'étaient reliées à aucune autre
    a = '>sneakers en promo</a>.</p>'
    if modele.count(a) == 1 and "/bstn-deals.html" not in modele and os.path.exists(os.path.join(racine, "bstn-deals.html")):
        open(os.path.join(racine, "en-stock.html"), "w", encoding="utf-8").write(modele.replace(
            a, '>sneakers en promo</a>, dont les <a href="/bstn-deals.html" style="text-decoration:underline">promos Nike et Jordan chez BSTN</a>.</p>'))


def liens_valides(racine):
    """Après le retrait des fiches incomplètes : enlève les liens vers une fiche qui n'existe plus."""
    for f in PAGES:
        p = os.path.join(racine, f)
        if os.path.exists(p):
            s = open(p, encoding="utf-8").read()
            t = re.sub(r'<a class="bs-fiche" href="/([^"]+)"[^>]*>.*?</a>', lambda m: m.group(0) if os.path.exists(os.path.join(racine, m.group(1))) else "", s)
            if t != s:
                open(p, "w", encoding="utf-8").write(t)


if __name__ == "__main__":
    pages_bstn(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "."))
