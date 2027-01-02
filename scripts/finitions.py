"""Dernières retouches des pages à la mise en ligne : menu sur téléphone, mention d'affiliation, image de partage, pages marques.
Appelé à la fin de pages_communes.py. Rien n'est enregistré dans le dépôt."""
import datetime, html, json, os, re

SITE = "https://sneakerdropfr.fr"
MENU = (("En stock", "/en-stock.html"), ("Sorties", "/sorties.html"), ("Restocks", "/restocks.html"), ("Deals", "/deals.html"),
        ("Hype Picks", "/hype-picks.html"), ("Calendrier", "/calendar.html"), ("Blog", "/blog/"))
MARQUES = {"nike": "Nike", "jordan": "Jordan", "adidas": "Adidas", "new balance": "New Balance"}
VOUS = ("privacy.html", "mentions-legales.html", "a-propos.html")      # pages au vouvoiement
AFFIL = "Certains liens sont des liens partenaires : SneakerDropFR peut toucher une commission, sans surcoût pour toi."
CSS = ('<style id="sdf-finitions">.sdf-menu{display:none}.sdf-affil{font-family:Barlow,sans-serif;font-size:.8rem;line-height:1.45;color:#6b6b6b;margin:.6rem auto;max-width:1100px}'
       '.sdf-affil--haut{padding:.5rem 1.5rem;margin:0 auto}footer .sdf-affil{padding:0 1.5rem}footer .sdf-affil a{color:inherit;text-decoration:underline}html[data-theme="dark"] .sdf-affil{color:#a5a5a5}'
       '@media(max-width:350px){.sdu-header .sdu-in{padding:0 .9rem;gap:.4rem}.sdu-header .sdu-b{padding-left:.7rem;padding-right:.7rem}}'
       '@media(max-width:640px){.sdf-menu{display:flex;gap:.5rem;overflow-x:auto;padding:.55rem 1rem;background:#fff;border-bottom:1px solid #e5e5e5;-webkit-overflow-scrolling:touch;scrollbar-width:none}.sdf-menu::-webkit-scrollbar{display:none}'
       ".sdf-menu a{flex:none;display:inline-flex;align-items:center;min-height:40px;padding:0 .95rem;border-radius:999px;border:1px solid #d9d9d9;background:#fff;color:#0a0a0a;font-family:'Barlow Condensed',sans-serif;font-weight:700;font-size:.92rem;text-decoration:none;white-space:nowrap}"
       '.sdf-menu a[aria-current]{background:#0a0a0a;border-color:#0a0a0a;color:#fff}html[data-theme="dark"] .sdf-menu{background:#111;border-color:#2a2a2a}html[data-theme="dark"] .sdf-menu a{background:#1a1a1a;border-color:#3a3a3a;color:#f0f0f0}'
       'html[data-theme="dark"] .sdf-menu a[aria-current]{background:#f0f0f0;color:#0a0a0a}}</style>')
_AWIN = "awin1.com"


def _menu(rel):
    ici = "/" + rel.replace("index.html", "") if rel.endswith("index.html") else "/" + rel
    liens = "".join(f'<a href="{u}"{" aria-current=" + chr(34) + "page" + chr(34) if u == ici else ""}>{n}</a>' for n, u in MENU)
    return f'<nav class="sdf-menu" aria-label="Menu">{liens}</nav>'


def pages(racine, raffles):
    n = {"menu": 0, "mention": 0, "partage": 0}
    for dp, dns, fns in os.walk(racine):
        if os.path.relpath(dp, racine).split(os.sep)[0] in ("images", ".git", "node_modules", "scripts", ".github", "tests", "assets"):
            dns[:] = []
            continue
        for f in fns:
            if not f.endswith(".html"):
                continue
            p = os.path.join(dp, f); rel = os.path.relpath(p, racine).replace(os.sep, "/")
            a = s = open(p, encoding="utf-8").read()
            if 'http-equiv="refresh"' in s[:3000]:      # redirection vers une fiche retirée du site : vers la page « En stock »
                m = re.search(r"url=(?:https://sneakerdropfr\.fr)?(/[^\"'?#>]+\.html)", s)
                if m and not os.path.exists(os.path.join(racine, m.group(1).lstrip("/"))):
                    t = s.replace(m.group(1), "/en-stock.html")
                    open(p, "w", encoding="utf-8").write(t)
                continue
            if 'id="sdf-finitions"' in s or "</head>" not in s:
                continue
            # Image de partage : une seule adresse, qui existe, et toujours complète
            s = re.sub(r"https://sneakerdropfr\.fr/assets/(?:images/)?og-cover\.(?:webp|jpg)(?:\?v=\d+)?", SITE + "/assets/images/og-cover.jpg?v=4", s)
            s = re.sub(r'(<meta[^>]+(?:og:image|twitter:image)"[^>]+content=")/', lambda m: m.group(1) + SITE + "/", s)
            n["partage"] += s != a
            if 'property="og:image"' not in s:
                s = s.replace("</head>", f'<meta property="og:image" content="{SITE}/assets/images/og-cover.jpg?v=4">\n<meta name="twitter:card" content="summary_large_image">\n</head>', 1)
            s = s.replace("/assets/images/placeholder.svg", "/placeholder.svg")
            s = re.sub(r'(target="_blank" rel="nofollow(?: sponsored)?)"', r'\1 noopener"', s)
            if rel != "index.html" and "</header>" in s:
                s = s.replace("</header>", "</header>" + _menu(rel), 1); n["menu"] += 1
            # Affiliation : au pied de toutes les pages, et près des liens quand il y en a
            i = s.rfind("</footer>")
            if i > 0:
                marques = " · ".join(f'<a href="/categories/{k.replace(" ", "-")}.html">{v}</a>' for k, v in MARQUES.items())
                s = s[:i] + f'<p class="sdf-affil">Marques : {marques}</p><p class="sdf-affil">{AFFIL} <a href="/a-propos.html">En savoir plus</a></p>' + s[i:]
            if rel.startswith("sorties/"):
                k = s.find('<section class="article__retailers"'); j = s.find("</h2>", k); z = s.find("</section>", k)
                if k > 0 and k < j < z and _AWIN in s[k:z]:
                    s = s[:j + 5] + f'<p class="sdf-affil">{AFFIL}</p>' + s[j + 5:]; n["mention"] += 1
                s = re.sub(r'(<a class="article__buy" href="[^"]*awin1\.com.*?</a>)', r'<p class="sdf-affil" style="flex-basis:100%;margin:0 0 .5rem">Lien partenaire, sans surcoût pour toi.</p>\1', s, count=1, flags=re.S)
            elif rel == "index.html":
                m = re.search(r'<div class="promo-bar" id="promo-bar"', s) or re.search(r'<section\b[^>]*id="drops-semaine"', s)
                if m:
                    s = s[:m.start()] + f'<p class="sdf-affil sdf-affil--haut">{AFFIL}</p>' + s[m.start():]; n["mention"] += 1
            elif _AWIN in s or rel in ("sorties.html", "hype-picks.html", "calendar.html", "restocks.html") or rel.startswith("categories/"):
                m = re.search(r"<main\b[^>]*>", s)
                if m and 'id="upcoming-grid"' not in m.group(0):
                    b = re.compile(r'\s*<a\b[^>]*class="es-bande"[^>]*>.*?</a>', re.S).match(s, m.end()); fin = b.end() if b else m.end()
                    s = s[:fin] + f'<p class="sdf-affil sdf-affil--haut">{AFFIL}</p>' + s[fin:]; n["mention"] += 1
                elif 'class="cat-section-title"' in s:
                    s = s.replace('<div class="cat-section-title"', f'<p class="sdf-affil sdf-affil--haut">{AFFIL}</p><div class="cat-section-title"', 1); n["mention"] += 1
            if rel in VOUS:
                s = s.replace(AFFIL, AFFIL.replace("pour toi", "pour vous"))
            if re.search(r"body *{[^}]*background: *#111", s[:4000]):
                s = s.replace('class="sdf-affil', 'style="color:#c4c4c4" class="sdf-affil')
            if not raffles:
                s = re.sub(r', les <a href="/raffles\.html">raffles en cours</a>', "", s).replace('<a href="/raffles.html">Raffles</a>', "")
                s = s.replace("🎟 Inscriptions ouvertes", "🎟 Tirages au sort")
            s = s.replace("</head>", CSS + "</head>", 1)
            an = datetime.date.today().year
            if an > 2026 and (rel in ("index.html", "sorties.html") or rel.startswith("categories/")):      # l'année des titres suit le calendrier
                s = re.sub(r"<title>.*?</title>|<meta[^>]+(?:description|title)\"[^>]*>|<h1.*?</h1>", lambda m: m.group(0).replace("2026", str(an)), s, flags=re.S)
            if rel == "deals.html":
                s = s.replace("i.date.substring(0,10)", "i.date.substring(0,10).split('-').reverse().join('/')").replace('src="${i.img}" alt=""', """src="${i.img}" alt="${i.name.replace(/&/g,'&amp;').replace(/"/g,'&quot;')}\"""")
            if s != a:
                open(p, "w", encoding="utf-8").write(s)
    return n


def marques(racine):
    """Pages Nike, Jordan, Adidas et New Balance : paires écrites dans la page (avant, elles n'apparaissaient qu'avec JavaScript)."""
    from pages_communes import STOCK_VALABLE_H, _groupe, _prix
    lire = lambda f: json.load(open(os.path.join(racine, f), encoding="utf-8")); e = lambda v: html.escape(str(v or ""), quote=True)
    venir, fini = lire("releases.json"), lire("releases_past.json"); jour = datetime.date.today().isoformat(); mtn = datetime.datetime.now(datetime.timezone.utc)
    try:
        caches = set(lire("scripts/fiches_masquees.json"))
    except (OSError, ValueError):
        caches = set()
    stock = {k: v["m"] for k, v in (lire("stock.json").get("paires") or {}).items() if v.get("m") and
             (mtn - datetime.datetime.strptime(v["vu"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=datetime.timezone.utc)).total_seconds() <= STOCK_VALABLE_H * 3600}
    mois = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split(); fait = 0
    def vente(x):
        """Jour affiché : la prochaine vente en magasin quand la première est passée (même règle que data_clean.js)."""
        d = str(x.get("date") or "")[:10]; suite = sorted(r["date"] for r in x.get("retailers") or [] if re.fullmatch(r"\d{4}-\d\d-\d\d", str(r.get("date") or "")) and r["date"] >= jour)
        lundi = (datetime.date.today() - datetime.timedelta(datetime.date.today().weekday())).isoformat()
        return suite[0] if d < lundi and suite and not x.get("past") else d
    venir = [{**x, "date": vente(x)} for x in venir]
    date = lambda d: f"{int(d[8:10])} {mois[int(d[5:7]) - 1]} {d[:4]}"
    ok = lambda x: x.get("id") not in caches and x.get("image_url") and re.fullmatch(r"\d{4}-\d\d-\d\d", str(x.get("date") or "")[:10]) and os.path.exists(os.path.join(racine, "sorties", f"{x['id']}.html"))

    def carte(x, bas):
        return (f'<article class="cat-card"><a href="/sorties/{e(x["id"])}.html" class="cat-card__img-link"><img src="{e(x["image_url"])}" alt="{e(x["title"])}" loading="lazy" width="300" height="180"></a>'
                f'<div class="cat-card__body"><h3 class="cat-card__title"><a href="/sorties/{e(x["id"])}.html">{e(x["title"])}</a></h3><div class="cat-card__infos">{bas}</div></div></article>')
    for cle, nom in MARQUES.items():
        p = os.path.join(racine, "categories", cle.replace(" ", "-") + ".html")
        if not os.path.exists(p):
            continue
        s = open(p, encoding="utf-8").read()
        if 'id="cat-stock"' in s:
            continue
        a_venir = sorted((x for x in venir + fini if _groupe(x) == cle and ok(x) and str(x["date"])[:10] >= jour), key=lambda x: x["date"])
        dispo = sorted((x for x in venir + fini if _groupe(x) == cle and ok(x) and x["id"] in stock and str(x["date"])[:10] < jour), key=lambda x: x["date"], reverse=True)
        bas = min((min(m["p"] for m in stock[x["id"]]) for x in dispo), default=0)
        c1 = "".join(carte(x, f'<span class="cat-card__date">{date(x["date"])}</span><span class="cat-card__price">{_prix(x.get("price"))}</span>') for x in a_venir)
        c2 = "".join(carte(x, f'<span class="cat-card__price">dès {_prix(min(m["p"] for m in stock[x["id"]]))}</span><span class="cat-card__date">{len(stock[x["id"]])} magasin{"s" if len(stock[x["id"]]) > 1 else ""}</span>') for x in dispo[:36])
        texte = f"<p>Sur cette page, tu retrouves les prochaines sorties {nom} en France, avec leur date et leur prix retail"
        texte += f", puis les paires {nom} déjà sorties qu'on trouve encore en magasin : {len(dispo)} en ce moment, à partir de {_prix(bas)}.</p>" if dispo else ".</p>"
        texte += "<p>Chaque fiche indique les magasins officiels qui proposent la paire, sans revendeur, avec les tailles et les prix relevés deux fois par jour. Le stock bouge vite : vérifie toujours ta taille chez le magasin.</p>"
        if a_venir:
            x = a_venir[0]; texte += f'<p>Prochaine sortie {nom} : <a href="/sorties/{e(x["id"])}.html" style="text-decoration:underline">{e(x["title"])}</a>, le {date(x["date"])}.</p>'
        s = s.replace('<div class="cat-loading">Chargement des drops...</div>', c1 or '<p style="grid-column:1/-1;text-align:center;color:var(--muted);padding:2rem">Aucune sortie annoncée pour le moment.</p>', 1)
        s = s.replace('id="cat-count">Chargement...', f'id="cat-count">{len(a_venir)} paire{"s" if len(a_venir) > 1 else ""} à venir', 1)
        s = s.replace('<button id="btn-past"', f'<section id="cat-stock"><h2 class="cat-section-title">{nom} encore en stock</h2><div class="cat-grid">{c2}</div>'
                      f'<p style="text-align:center;padding:0 1.5rem 1rem"><a href="/en-stock.html" style="text-decoration:underline;font-weight:700">Voir toutes les paires en stock, avec le filtre par taille</a></p></section>'
                      f'<section style="max-width:760px;margin:1rem auto;padding:0 1.5rem;line-height:1.65"><h2 class="cat-section-title" style="padding:1rem 0 .5rem">Les sneakers {nom}</h2>{texte}</section><button id="btn-past"', 1)
        liste = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Sneakers {nom}", "url": f"{SITE}/categories/{cle.replace(' ', '-')}.html", "inLanguage": "fr-FR",
                 "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i, "name": x["title"], "url": f"{SITE}/sorties/{x['id']}.html"} for i, x in enumerate(a_venir + dispo[:36], 1)]}}
        s = s.replace("</head>", '<script type="application/ld+json">' + json.dumps(liste, ensure_ascii=False).replace("</", "<\\/") + "</script></head>", 1)
        s = s.replace("</head>", '<style>#cat-stock .cat-card__infos{margin-bottom:0}.cat-card__title{line-height:1.25}section p{margin-bottom:.8rem}</style></head>', 1)
        open(p, "w", encoding="utf-8").write(s); fait += 1
    return fait


# Guides du blog proposés en bas des fiches : (adresse, titre, mots qui le rendent pertinent ; vide = toutes les paires)
GUIDES = (("travis-scott-jordan-histoire-collab", "Travis Scott x Jordan : l'histoire d'une collaboration", ("travis scott",)),
          ("air-jordan-1-guide-achat-2026", "Air Jordan 1 : le guide d'achat complet", ("jordan",)),
          ("new-balance-550-pourquoi-tout-le-monde-en-veut", "New Balance 550 : l'histoire de son grand retour", ("new balance",)),
          ("histoire-adidas-samba-pourquoi-si-populaire", "L'histoire de l'Adidas Samba", ("adidas",)),
          ("comment-ne-pas-rater-un-drop-nike-2026", "Comment ne pas rater un drop Nike", ("nike", "jordan")),
          ("comment-authentifier-sneakers-fake-vs-real", "Comment authentifier une paire de sneakers", ()),
          ("comment-suivre-drops-sneakers-temps-reel", "Comment suivre les drops en temps réel", ()),
          ("guide-complet-raffles-sneakers-2026", "Raffles sneakers : le guide complet", ()),
          ("meilleurs-sites-acheter-sneakers-france", "Où acheter ses sneakers en France", ()),
          ("glossaire-sneakers-termes-a-connaitre", "Glossaire : tous les termes à connaître", ()))


def guides(racine):
    """Trois guides du blog en bas de chaque fiche : un ou deux sur la marque, puis des guides généraux qui tournent d'une fiche à l'autre."""
    la = [g for g in GUIDES if os.path.exists(os.path.join(racine, "blog", g[0] + ".html"))]; n = 0
    gen = [g for g in la if not g[2]]; d = os.path.join(racine, "sorties")
    for f in sorted(os.listdir(d)):
        if not f.endswith(".html"):
            continue
        p = os.path.join(d, f)
        with open(p, encoding="utf-8") as h:
            s = h.read()
        if s.count('<div class="article__cta">') != 1 or 'id="sdf-guides"' in s:
            continue
        m = re.search(r'class="article__brand"[^>]*>([^<]*)<', s); t = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        mots = ((m.group(1) if m else "") + " " + (t.group(1) if t else f.replace("-", " "))).lower()
        choix = [g for g in la if g[2] and any(k in mots for k in g[2])][:2]; i = sum(map(ord, f))
        choix += [gen[(i + k) % len(gen)] for k in range(min(3 - len(choix), len(gen)))] if gen else []
        if not choix:
            continue
        bloc = ('<section id="sdf-guides" style="margin:2.5rem 0"><h2 style="font-family:var(--font-display);font-size:1.8rem;text-transform:uppercase;margin-bottom:1rem">À lire sur le blog</h2>'
                '<div style="display:grid;gap:.6rem">' + "".join(f'<a href="/blog/{a}.html" style="display:flex;align-items:center;justify-content:space-between;gap:1rem;min-height:48px;padding:.6rem 1.1rem;'
                f'border:1px solid var(--border);border-radius:10px;color:var(--text);text-decoration:none;font-weight:600">{html.escape(b, quote=False)}<span aria-hidden="true">→</span></a>' for a, b, _ in choix) + "</div></section>\n      ")
        with open(p, "w", encoding="utf-8") as h:
            h.write(s.replace('<div class="article__cta">', bloc + '<div class="article__cta">', 1)); n += 1
    return n


def finitions(racine):
    try:
        print(f"  guides du blog : {guides(racine)} fiches")
    except Exception as err:
        print(f"  guides du blog : non ajoutés ({type(err).__name__} {err})")
    try:
        m = marques(racine)
    except Exception as err:
        m = 0; print(f"  pages marques : laissées telles quelles ({type(err).__name__} {err})")
    with open(os.path.join(racine, "releases.json"), encoding="utf-8") as f:
        raffles = any(r.get("raffle") for x in json.load(f) for r in x.get("retailers") or [])
    n = pages(racine, raffles)
    print(f"  finitions : menu téléphone {n['menu']}, mention près des liens {n['mention']}, images de partage {n['partage']}, pages marques {m}")
