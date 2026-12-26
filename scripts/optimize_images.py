#!/usr/bin/env python3
"""Au déploiement (dossier de travail, rien n'est commité) : allège les photos trop lourdes.
Même fichier, même adresse, même photo : seules les images de plus de 1200 px et de plus de 150 Ko
sont redimensionnées à 1200 px maximum et réenregistrées dans leur format d'origine.
Recadre aussi en carré les photos où la paire est perdue au milieu d'un grand fond uni.
Les originaux du dépôt et les image_url ne changent jamais."""
import os, sys, io
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageChops, ImageFilter

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAX, MIN_BYTES = 1200, 150_000


def recadre(im):
    """Carré autour de la paire si elle occupe moins de 80 % du cadre et que tout le bord est uni ; sinon None."""
    transparent = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
    src = im.convert("RGBA" if transparent else "RGB")
    if transparent:
        plat = Image.new("RGBA", src.size, "white"); plat.alpha_composite(src); plat = plat.convert("RGB")
        if src.getchannel("A").getpixel((2, 2)) not in (0, 255):
            return None
    else:
        plat = src
    W, H = src.size
    if min(W, H) < 300:
        return None
    ech = max(W, H) / 500
    p = plat.resize((max(1, round(W / ech)), max(1, round(H / ech))), Image.BOX); w, h = p.size
    fond = p.getpixel((1, 1))
    r, g, b = ImageChops.difference(p, Image.new("RGB", p.size, fond)).split()
    ecart = ImageChops.lighter(ImageChops.lighter(r, g), b)
    for bande in ((0, 0, w, 4), (0, h - 4, w, h), (0, 0, 4, h), (w - 4, 0, w, h)):
        if ecart.crop(bande).getextrema()[1] > 10:      # décor, dégradé, texte ou paire qui touche le bord : on ne touche à rien
            return None
    boite = ecart.point(lambda v: 255 if v > 9 else 0).filter(ImageFilter.MedianFilter(5)).getbbox()      # sans les poussières isolées
    if not boite:
        return None
    x0, y0, x1, y1 = [v * ech for v in boite]
    paire = max(x1 - x0, y1 - y0)
    if paire >= 0.8 * max(W, H) or paire < 0.2 * max(W, H):
        return None
    cote = round(paire * 1.1); gx = round((x0 + x1 - cote) / 2); gy = round((y0 + y1 - cote) / 2)
    toile = Image.new(src.mode, (cote, cote), src.getpixel((2, 2)))
    toile.paste(src.crop((max(gx, 0), max(gy, 0), min(gx + cote, W), min(gy + cote, H))), (max(-gx, 0), max(-gy, 0)))
    return toile


def one(path):
    try:
        im = Image.open(path); fmt = (im.format or "").upper()
        if fmt in ("WEBP", "JPEG", "PNG") and not getattr(im, "is_animated", False):
            icc = im.info.get("icc_profile"); neuf = recadre(im)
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
    print(f"  photos recadrées autour de la paire : {len(rec)}")
    n = sum(1 for s in saved if s)
    print(f"  images : {n} allégée(s) sur {len(files)}, {sum(saved) / 1e6:.1f} Mo gagnés")


if __name__ == "__main__":
    main()
