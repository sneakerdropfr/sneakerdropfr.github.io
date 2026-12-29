#!/usr/bin/env python3
"""Au déploiement (dossier de travail, rien n'est commité) : allège les photos trop lourdes.
Même fichier, même adresse, même photo : seules les images de plus de 1200 px et de plus de 150 Ko
sont redimensionnées à 1200 px maximum et réenregistrées dans leur format d'origine.
Donne aussi la même présentation à toutes les photos de produit (carré, même taille de paire, même fond).
Les originaux du dépôt et les image_url ne changent jamais."""
import os, sys, io
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageChops, ImageFilter

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAX, MIN_BYTES = 1200, 150_000


FOND = 255      # blanc, comme le cadre des photos sur le site
PLACE = 0.92    # part du cadre occupée par la paire


def _bord(p):
    """(couleur du bord, part du bord qui a cette couleur)."""
    w, h = p.size; e = max(2, max(w, h) // 170); px = []
    for z in ((0, 0, w, e), (0, h - e, w, h), (0, 0, e, h), (w - e, 0, w, h)):
        o = p.crop(z).tobytes(); px += [o[i:i + 3] for i in range(0, len(o), 3)]
    m = tuple(sorted(c)[len(px) // 2] for c in zip(*px))
    return m, sum(max(abs(a - b) for a, b in zip(q, m)) <= 12 for q in px) / len(px)


def _ecart(p, fond):
    r, g, b = ImageChops.difference(p, Image.new("RGB", p.size, fond)).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def _carre(src, boite, couleur):
    x0, y0, x1, y1 = boite; cote = max(1, round(max(x1 - x0, y1 - y0) / PLACE)); W, H = src.size
    gx, gy = round((x0 + x1 - cote) / 2), round((y0 + y1 - cote) / 2)
    toile = Image.new(src.mode, (cote, cote), couleur)
    toile.paste(src.crop((max(gx, 0), max(gy, 0), min(gx + cote, W), min(gy + cote, H))), (max(-gx, 0), max(-gy, 0)))
    return toile


def recadre(im):
    """Même présentation pour toutes les photos de produit : carré, paire centrée à la même taille, fond blanc (ou transparent).
    None si la photo a un décor, un dégradé ou un fond de couleur : elle n'est pas touchée."""
    if min(im.size) < 90:
        return None
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        src = im.convert("RGBA"); alpha = src.getchannel("A")
        if alpha.getextrema()[0] < 128:
            boite = alpha.point(lambda v: 255 if v > 12 else 0).getbbox()
            return _carre(src, boite, (FOND, FOND, FOND, 0)) if boite else None
        plat = Image.new("RGBA", src.size, "white"); plat.alpha_composite(src); src = plat.convert("RGB")
    else:
        src = im.convert("RGB")
    for _ in range(3):      # un cadre blanc peut entourer une photo à fond gris
        W, H = src.size; ech = max(W, H) / 500
        if min(W, H) < 60:
            return None
        p = src.resize((max(1, round(W / ech)), max(1, round(H / ech))), Image.BOX)
        coin = p.getpixel((1, 1)); cadre = _ecart(p, coin).point(lambda v: 255 if v > 5 else 0).filter(ImageFilter.MedianFilter(5)).getbbox()
        if cadre and min(coin) > 235 and (cadre[2] - cadre[0]) * (cadre[3] - cadre[1]) < 0.97 * p.size[0] * p.size[1] and min(cadre[2] - cadre[0], cadre[3] - cadre[1]) > 40:
            x0, y0, x1, y1 = cadre; z = (x0 + 3 * (x0 > 0), y0 + 3, x1 - 3 * (x1 < p.size[0]), y1 - 3); f2, part2 = _bord(p.crop(z))
            if part2 > 0.5 and max(abs(a - b) for a, b in zip(f2, coin)) > 5:      # bandes blanches autour d'une photo à fond gris
                if min(f2) < 195 or max(f2) - min(f2) > 14:
                    return None
                src = src.crop(tuple(round(v * ech) for v in z)); continue
        fond, part = _bord(p)
        if min(fond) < 195 or max(fond) - min(fond) > 14 or part < 0.6:
            return None
        boite = _ecart(p, fond).point(lambda v: 255 if v > 9 else 0).filter(ImageFilter.MedianFilter(5)).getbbox()
        if not boite:
            return None
        x0, y0, x1, y1 = boite
        if part < 0.93:     # la paire touche le bord : accepté seulement si les quatre coins sont bien du fond
            w, h = p.size; k = max(4, w // 25)
            if any(_ecart(p.crop(z), fond).getextrema()[1] > 26 for z in ((0, 0, k, k), (w - k, 0, w, k), (0, h - k, k, h), (w - k, h - k, w, h))):
                return None
        src = src.point([min(255, round(v * FOND / c)) for c in fond for v in range(256)])      # le fond devient blanc
        if max(src.size) > 2400:
            r = 2400 / max(src.size); src = src.resize((round(src.width * r), round(src.height * r)), Image.LANCZOS); ech *= r
        return _carre(src, tuple(v * ech for v in (x0, y0, x1, y1)), (FOND, FOND, FOND))
    return None


def one(path):
    try:
        im = Image.open(path); fmt = (im.format or "").upper()
        if fmt in ("WEBP", "JPEG", "PNG") and not getattr(im, "is_animated", False):
            icc = im.info.get("icc_profile"); neuf = recadre(im) if f"{os.sep}images{os.sep}" in os.path.abspath(path) and "/assets/" not in path.replace(os.sep, "/") else None
            if neuf:
                if max(neuf.size) > MAX:
                    neuf.thumbnail((MAX, MAX), Image.LANCZOS)
                buf = io.BytesIO(); opt = {"PNG": {"optimize": True}, "WEBP": {"quality": 86, "method": 4}, "JPEG": {"quality": 88, "optimize": True, "progressive": True}}[fmt]
                neuf.save(buf, fmt, **opt, **({"icc_profile": icc} if icc else {}))
                avant = os.path.getsize(path); open(path, "wb").write(buf.getvalue())
                return ("recadree", avant - len(buf.getvalue()))
    except Exception:
        pass
    return allege(path)


def allege(path):
    try:
        size = os.path.getsize(path)
        if size < MIN_BYTES:
            return 0
        im = Image.open(path)
        fmt = (im.format or "").upper()
        if fmt not in ("WEBP", "JPEG", "PNG"):
            return 0
        if max(im.size) <= MAX and fmt == "PNG":
            return 0
        im.load()
        if max(im.size) > MAX:
            im.thumbnail((MAX, MAX), Image.LANCZOS)
        buf = io.BytesIO()
        if fmt == "WEBP":
            im.save(buf, "WEBP", quality=82, method=4)
        elif fmt == "JPEG":
            im.convert("RGB").save(buf, "JPEG", quality=84, optimize=True, progressive=True)
        else:
            im.save(buf, "PNG", optimize=True)
        data = buf.getvalue()
        if len(data) < size * 0.9:
            open(path, "wb").write(data)
            return size - len(data)
    except Exception:
        pass
    return 0


def main():
    files = []
    for d in ("images", os.path.join("assets", "images")):
        for dp, _, fns in os.walk(os.path.join(ROOT, d)):
            files += [os.path.join(dp, f) for f in fns if f.lower().endswith((".webp", ".jpg", ".jpeg", ".png"))]
    with ProcessPoolExecutor() as ex:
        saved = list(ex.map(one, files, chunksize=8))
    rec = [s[1] for s in saved if isinstance(s, tuple)]; saved = [s for s in saved if not isinstance(s, tuple)]
    print(f"  photos mises au même format : {len(rec)}")
    n = sum(1 for s in saved if s)
    print(f"  images : {n} allégée(s) sur {len(files)}, {sum(saved) / 1e6:.1f} Mo gagnés")


def sans_scripts():
    """Mise en ligne seulement : les scripts et notes internes ne sont pas des pages du site (le dépôt, lui, ne change pas)."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    import shutil
    n = 0
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in (".git", ".github", "images", "_site")]
        for d in [d for d in dns if d in ("tests", "__pycache__")]:
            shutil.rmtree(os.path.join(dp, d), ignore_errors=True); dns.remove(d)
        for f in fns:
            if f.endswith((".py", ".pyc", ".sh", ".md")) or f == "=0":
                os.remove(os.path.join(dp, f)); n += 1
    print(f"  fichiers internes non publiés : {n}")


if __name__ == "__main__":
    main()
    sans_scripts()
