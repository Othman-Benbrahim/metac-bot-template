"""Diagnostic (2026-12-15) : le banc des dossiers trouve 0 question candidate depuis le 13/12. Compte à chaque filtre."""
import collections
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, ".")
import banc_dossiers as bd
import dossiers_possibles as dp
import questions_externes as qe

auj = datetime.now(timezone.utc).date()
D = dp.lire()
print("fichier dossiers :", dp.fichier(), "existe :", dp.fichier().exists(), "; dossiers :", len(D))
print("dates des dossiers :", collections.Counter(d.get("date") for d in D.values()).most_common(10))
E = qe.lire()
debut = max(bd.DEBUT, (auj - timedelta(days=bd.FRAICHEUR)).isoformat())
M = [q for q in E if q.get("plateforme") == "manifold" and q.get("categorie") == "BINARY"]
F = [q for q in M if debut <= q.get("cree", "") <= auj.isoformat()]
B = [q for q in F if not qe.bruit(q["titre"])]
T = [(q, dp.trouver(q["titre"], D, avant=q["cree"])) for q in B]
print(f"manifold binaires {len(M)} ; fraîches (depuis {debut}) {len(F)} ; sans bruit {len(B)} ; "
      f"avec dossier {sum(1 for _, t in T if t)}")
sans_date = [q for q in B if dp.trouver(q["titre"], D)]
print("avec dossier si on ignorait la date :", len(sans_date))
for q in B[:5]:
    print(" -", q["cree"], q["titre"][:90])
