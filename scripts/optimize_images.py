#!/usr/bin/env python3
"""Au déploiement (dossier de travail, rien n'est commité) : allège les photos trop lourdes.
Même fichier, même adresse, même photo : seules les images de plus de 1200 px et de plus de 150 Ko
sont redimensionnées à 1200 px maximum et réenregistrées dans leur format d'origine.
Les originaux du dépôt et les image_url ne changent jamais."""
import os, sys, io
from concurrent.futures import ProcessPoolExecutor
from PIL import Image

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAX, MIN_BYTES = 1200, 150_000


def one(path):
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
    n = sum(1 for s in saved if s)
    print(f"  images : {n} allégée(s) sur {len(files)}, {sum(saved) / 1e6:.1f} Mo gagnés")


if __name__ == "__main__":
    main()
