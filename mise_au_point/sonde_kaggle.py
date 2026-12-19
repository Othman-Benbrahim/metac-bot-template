"""Sonde (2026-12-19, clés Kaggle mises par l'auteur) : robots.txt, licence, date de mise à jour et structure du jeu
« Massive Missile Attacks on Ukraine » (piterfm). Aucune écriture dans le dépôt. Les clés ne sont jamais affichées."""
import csv
import io
import os
import sys
import zipfile

import httpx

sys.path.insert(0, ".")
import politesse  # noqa: E402

JEU = "piterfm/massive-missile-attacks-on-ukraine"
u, k, t = (os.environ.get(x, "").strip() for x in ("KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_API_TOKEN"))
print("clés présentes :", {"KAGGLE_USERNAME": bool(u), "KAGGLE_KEY": bool(k), "KAGGLE_API_TOKEN": bool(t)})
auth = (u, k) if u and k else None
entetes = {"User-Agent": politesse.UA, **({"Authorization": f"Bearer {t}"} if t and not auth else {})}
with httpx.Client(headers=entetes, auth=auth, timeout=120, follow_redirects=True) as c:
    r = c.get("https://www.kaggle.com/robots.txt")
    print("robots.txt :", r.status_code)
    for l in r.text.splitlines():
        if "api" in l.lower() or l.lower().startswith("user-agent"):
            print("   ", l)
    for url in (f"https://www.kaggle.com/api/v1/datasets/view/{JEU}",
                f"https://www.kaggle.com/api/v1/datasets/download/{JEU}"):
        print("\n", url, "autorisé" if politesse.autorise(c, url) else "REFUSÉ par robots.txt")
    r = c.get(f"https://www.kaggle.com/api/v1/datasets/view/{JEU}")
    print("métadonnées :", r.status_code)
    if r.status_code == 200:
        m = r.json()
        for cle in ("title", "licenseName", "lastUpdated", "totalBytes", "usabilityRating", "subtitle", "ownerName"):
            print(f"   {cle} : {m.get(cle)}")
        for f in (m.get("files") or [])[:20]:
            print("   fichier :", f.get("name"), f.get("totalBytes"))
    r = c.get(f"https://www.kaggle.com/api/v1/datasets/download/{JEU}")
    print("téléchargement :", r.status_code, len(r.content), "octets")
    if r.status_code == 200:
        z = zipfile.ZipFile(io.BytesIO(r.content))
        for n in z.namelist():
            if n.endswith(".csv"):
                lignes = list(csv.reader(io.StringIO(z.read(n).decode("utf-8", "replace"))))
                print(f"\n== {n} : {len(lignes) - 1} lignes")
                for l in lignes[:3] + lignes[-2:]:
                    print("   ", l[:14])
