#!/usr/bin/env python3
"""Dernière étape avant la mise en ligne (GitHub Actions seulement, dossier de travail : le dépôt ne change pas).
1. Retire les fichiers internes : scripts, notes, tests, données qu'aucune page n'utilise.
2. Contrôle le site. En cas de problème grave, la publication s'arrête et le site garde sa version précédente."""
import json, os, re, shutil, sys

INUTILES = ("affiliate_mapping.json", "liens_morts.json", "manual_retailers.json", "retailer_sources.json", "sku_database.json", "wtc_cursor.json",
            "scripts/direct_links.json", "scripts/fiches_noindex.json", "=0")
INTERNES = (".py", ".pyc", ".sh", ".md")
SECRETS = {"jeton Telegram": r"(?<!\d)\d{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])", "jeton GitHub": r"gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50,}", "clé Awin": r"apikey/[0-9a-f]{32}"}
MENTION = "Certains liens sont des liens partenaires"


def parcours(racine, sauf=(".git", ".github", "images", "_site")):
    for dp, dns, fns in os.walk(racine):
        dns[:] = [d for d in dns if d not in sauf]
        yield dp, dns, fns


def nettoyer(racine, garder=()):
    n = 0
    for f in INUTILES:
        if os.path.exists(os.path.join(racine, f)):
            os.remove(os.path.join(racine, f)); n += 1
    for dp, dns, fns in parcours(racine):
        for d in [d for d in dns if d in ("tests", "__pycache__")]:
            shutil.rmtree(os.path.join(dp, d)); dns.remove(d); n += 1
        for f in fns:
            if f.endswith(INTERNES) and f not in garder:
                os.remove(os.path.join(dp, f)); n += 1
    return n


def controler(racine):
    """Liste des problèmes graves (vide : on peut publier)."""
    pb, pages, fiches, sans_menu, sans_mention = [], 0, 0, [], []
    for dp, _, fns in parcours(racine):
        for f in fns:
            p = os.path.join(dp, f); rel = os.path.relpath(p, racine).replace(os.sep, "/")
            if f.endswith(INTERNES):
                pb.append(f"fichier interne encore présent : {rel}")
            if not f.endswith((".html", ".js", ".json", ".txt", ".xml", ".css")):
                continue
            with open(p, encoding="utf-8", errors="replace") as h:
                s = h.read()
            pb += [f"{nom} dans {rel}" for nom, motif in SECRETS.items() if re.search(motif, s)]
            if not f.endswith(".html") or 'http-equiv="refresh"' in s[:3000]:
                continue
            pages += 1; fiches += rel.startswith("sorties/")
            if rel != "index.html" and 'class="sdf-menu"' not in s:
                sans_menu.append(rel)
            if "awin1.com" in s and MENTION not in s:
                sans_mention.append(rel)
    if pages < 800 or fiches < 700:
        pb.append(f"site incomplet : {pages} pages dont {fiches} fiches")
    if len(sans_menu) > 20:
        pb.append(f"menu du téléphone absent de {len(sans_menu)} pages")
    if len(sans_mention) > 5:
        pb.append(f"mention d'affiliation absente de {len(sans_mention)} pages")
    for nom, mini in (("releases.json", 1), ("releases_past.json", 600)):
        try:
            with open(os.path.join(racine, nom), encoding="utf-8") as h:
                n = len(json.load(h))
            if n < mini:
                pb.append(f"{nom} : {n} paire(s) seulement")
        except (OSError, ValueError, TypeError):
            pb.append(f"{nom} illisible")
    try:      # chaque paire à venir doit avoir sa fiche (sinon la création des fiches a échoué)
        with open(os.path.join(racine, "releases.json"), encoding="utf-8") as h, open(os.path.join(racine, "scripts/fiches_masquees.json"), encoding="utf-8") as m:
            masquees = set(json.load(m)); vides = [x["id"] for x in json.load(h) if x.get("id") and x["id"] not in masquees and not os.path.exists(os.path.join(racine, "sorties", x["id"] + ".html"))]
        if len(vides) > 2:
            pb.append(f"{len(vides)} paires à venir sans fiche : {', '.join(vides[:3])}")
        elif vides:
            print(f"::warning::sans fiche : {', '.join(vides)}")
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    for nom in ("index.html", "sitemap.xml", "robots.txt", "CNAME", "scripts/fiches_masquees.json"):
        if not os.path.exists(os.path.join(racine, nom)):
            pb.append(f"{nom} absent")
    print(f"  contrôle : {pages} pages, {fiches} fiches, sans menu {len(sans_menu)}, sans mention {len(sans_mention)} {(sans_menu + sans_mention)[:5]}")
    return pb


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit("Réservé à la mise en ligne : ce script retire des fichiers du dossier.")
    racine = sys.argv[1] if len(sys.argv) > 1 else "."
    print(f"  fichiers internes non publiés : {nettoyer(racine)}")
    problemes = controler(racine)
    for p in problemes[:20]:
        print(f"::error::Publication arrêtée : {p}")
    sys.exit(1 if problemes else 0)
