"""Prévision C2 du mois suivant, affichée sur l'Atlas (preenregistrements/c2-confirmation-2026.md, validé par l'auteur le
2026-12-14 à 6 h 43 : « modèle en confirmation »). Même modèle et même règle d'apprentissage que la partie A
(banc_c2_2026.py) ; prévision pour le premier mois sans chiffres UCDP. Remplace l'ancienne brique en ombre
(views-candidats.md) ; l'ancienne reste calculée à part (brique_conflit.py) mais n'est pas affichée.
Retrait prévu : si la partie A ou la partie B donne « ne tient pas », la couche est retirée de l'Atlas.

    uv run --with scikit-learn==1.5.2 python brique_c2.py
Sortie : registre/brique-conflit-c2/carte.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import banc_c2_2026 as b
import banc_views as bv
import brique_conflit as bq

SORTIE = Path("registre/brique-conflit-c2/carte.json")


def main() -> int:
    verdict = None
    if b.SORTIE.exists():
        verdict = json.loads(b.SORTIE.read_text(encoding="utf-8")).get("verdict")
    if verdict == "ne tient pas":                       # retrait prévu par le préenregistrement
        SORTIE.parent.mkdir(parents=True, exist_ok=True)
        SORTIE.write_text(json.dumps({"retiree": True, "verdict_partie_a": verdict, "pays": [],
                                      "raison": "partie A de c2-confirmation-2026.md : « ne tient pas » face à VIEWS"},
                                     ensure_ascii=False, indent=1), encoding="utf-8")
        print("C2 retiré (partie A : ne tient pas)")
        return 0
    if not b.lecture_a_jour():
        print("CSV UCDP lu avec une ancienne façon de lire : relancer lecture_cartes d'abord (rien écrit)")
        return 1
    an = int(bv.mois_str(b.fin_donnees() + 1)[:4])
    pays, M, fin, X, Y, TT, PI, mod = b.apprendre(an, an_provisoire=None)
    ici = TT == fin
    p = mod.predict_proba(X[ici])[:, 1]
    _, noms, _ = bq.lire(("historique", "cumul_annee", "mois"))
    lignes = sorted(({"iso3": pays[PI[i]], "nom": noms.get(pays[PI[i]], pays[PI[i]]), "p": round(float(p[k]), 4),
                      "morts_etat_mois_info": float(M["sb"][PI[i], fin - b.DEBUT])}
                     for k, i in enumerate(np.nonzero(ici)[0])), key=lambda x: -x["p"])
    out = {"titre": f"Risque d'au moins 25 morts de violence d'État (UCDP) en {bv.mois_str(fin + 1)}",
           "mois_info": bv.mois_str(fin), "mois_cible": bv.mois_str(fin + 1),
           "modele": "C2 : gradient boosting calibré (views-candidats.md), en confirmation (c2-confirmation-2026.md)",
           "appris_jusqua": f"cibles de décembre {an - 2}", "verdict_partie_a": verdict,
           "genere": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "pays": lignes}
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{out['titre']} : {len(lignes)} pays ; les 5 plus hauts : "
          + ", ".join(f"{x['iso3']} {x['p']:.2f}" for x in lignes[:5]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
