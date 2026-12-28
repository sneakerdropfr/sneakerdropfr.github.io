"""Vrais restocks : tailles revenues d'un relevé de stock à l'autre (historique de stock.json dans git), sur les derniers jours.
Appelé par pages_communes.py à la mise en ligne. Rien n'est enregistré dans le dépôt."""
import datetime, json, os, re, subprocess

FENETRE_J = 7       # restocks affichés
APRES_SORTIE_J = 7  # avant ce délai, c'est la sortie elle-même, pas un restock
MINI_TAILLES = 2    # une seule taille, c'est souvent un simple retour client


def releves(racine):
    """[(heure UTC, paires)] du plus ancien au plus récent. Liste vide si l'historique n'est pas lisible."""
    git = lambda *a: subprocess.run(["git", "-C", racine, *a], capture_output=True, timeout=120, check=True).stdout
    if os.path.exists(os.path.join(git("rev-parse", "--absolute-git-dir").decode().strip(), "shallow")):
        git("fetch", "-q", f"--shallow-since={FENETRE_J + 2} days ago", "--filter=blob:none", "origin", "main")
    L = []
    for l in git("log", f"--since={FENETRE_J + 2} days ago", "--format=%H %ct", "--", "stock.json").decode().split("\n")[::-1]:
        if l:
            h, t = l.split()
            try:
                L.append((datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc), json.loads(git("show", f"{h}:stock.json"))["paires"]))
            except (subprocess.SubprocessError, ValueError, KeyError):
                continue
    return L


def restocks(L, fiches, mtn=None):
    """[{id, quand, m: [magasin actuel + 'r' tailles revenues]}], les plus récents d'abord."""
    mtn = mtn or datetime.datetime.now(datetime.timezone.utc); vus = {}; trouve = {}
    if len(L) < 2:
        return []
    for (_, a), (quand, b) in zip(L, L[1:]):
        for k, v in a.items():
            for m in v.get("m") or []:
                vus.setdefault(k, set()).add(m["n"])
        for k, v in b.items():
            x = fiches.get(k); d = str((x or {}).get("date") or "")[:10]
            if not x or k not in a or a[k].get("vu") == v.get("vu") or not re.fullmatch(r"\d{4}-\d\d-\d\d", d):
                continue
            if (quand.date() - datetime.date.fromisoformat(d)).days < APRES_SORTIE_J or (mtn - quand).days >= FENETRE_J:
                continue
            avant = {m["n"]: set(m["t"].split()) for m in a[k].get("m") or []}
            for m in v.get("m") or []:
                t = set(m["t"].split()); o = avant.get(m["n"])
                if o is None:                       # magasin absent : restock seulement s'il a déjà été vu, ou si la paire n'était plus nulle part
                    if m["n"] not in vus.get(k, ()) and avant:
                        continue
                    neuf = t
                else:
                    neuf = t - o
                    if len(o) >= 3 and not (o & t):     # le magasin a changé sa façon d'écrire les tailles
                        continue
                if len(neuf) >= MINI_TAILLES:
                    trouve.setdefault(k, {})[m["n"]] = (quand, neuf)
    R = []
    for k, mags in trouve.items():
        ici = {m["n"]: m for m in (L[-1][1].get(k) or {}).get("m") or []}; gard = []
        for n, (quand, neuf) in mags.items():
            reste = [z for z in ici[n]["t"].split() if z in neuf] if n in ici else []       # encore là au dernier relevé
            if len(reste) >= MINI_TAILLES:
                gard.append((quand, {**ici[n], "r": reste}))
        if gard:
            gard.sort(key=lambda g: (-g[0].timestamp(), g[1]["p"]))
            R.append({"id": k, "quand": gard[0][0], "m": [g[1] for g in gard]})
    return sorted(R, key=lambda r: (-r["quand"].timestamp(), -sum(len(m["r"]) for m in r["m"])))
