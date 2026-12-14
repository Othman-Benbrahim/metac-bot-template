"""Diagnostic (sans verdict, ne touche pas banc-c2-2026-a.json) : pourquoi VIEWS fait-il moins bien en 2026
(Brier 0,056) qu'en 2022-2025 (0,030) ? Demandé par l'auteur le 2026-12-14 à 8 h 32.
Par mois de 2022 à 2026, même vérité et mêmes pays que les bancs : Brier de VIEWS et de la persistance, part de mois
« à au moins 25 morts », probabilité moyenne de VIEWS, publication et colonne utilisées, retard de la publication.
Sortie : registre/diag-views-2026.json (agrégats seulement ; les données VIEWS restent sur le serveur).
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

import banc_c2_2026 as b
import banc_conflit_pays_mois as bc
import banc_views as bv

SORTIE = Path("registre/diag-views-2026.json")


def lire_colonnes(f: Path, mois: str) -> dict[str, dict[str, float]]:
    """{colonne : {pays : valeur}} pour le mois visé, toutes les colonnes « dich » présentes."""
    out: dict[str, dict[str, float]] = {}
    with gzip.open(f, "rt", encoding="utf-8") as h:
        for r in csv.DictReader(h):
            if r["mois"] == mois and "dich" in r["colonne"]:
                out.setdefault(r["colonne"], {})[r["pays"]] = float(r["valeur"])
    return out


def main() -> int:
    pubs_brutes = json.loads((bv.VIEWS / "publications.json").read_text(encoding="utf-8"))
    pubs = bv.choisir_publications(pubs_brutes)
    pays, _, voisins = bc.charger()
    fin = b.fin_donnees()
    M = b.panneaux(pays, voisins, fin, b.ANNEE)
    lignes, cache = [], {}
    for t in range(bc.mois_index("2021-12"), fin):
        info, cible = bv.mois_str(t), bv.mois_str(t + 1)
        pub = pubs.get(info)
        if pub is None:
            lignes.append({"cible": cible, "publication": None})
            continue
        if pub["publication"] not in cache:
            f = bv.VIEWS / f"{pub['publication']}.csv.gz"
            cache[pub["publication"]] = f
        cols = lire_colonnes(cache[pub["publication"]], cible) if cache[pub["publication"]].exists() else {}
        utilisee = next((c for c in bv.COLONNES_DICH if c in cols), None)
        j = t - b.DEBUT
        y, pv, pp = [], [], []
        for i, p in enumerate(pays):
            v = (cols.get(utilisee) or {}).get(p)
            if v is None:
                continue
            y.append(float(M["sb"][i, j + 1] >= bc.SEUIL))
            pv.append(v)
            pp.append(float(M["sb"][i, j] >= bc.SEUIL))
        lignes.append({"cible": cible, "publication": pub["publication"], "sortie": pub.get("sortie"),
                       "colonnes_dich": sorted(cols), "colonne_utilisee": utilisee, "pays": len(y),
                       "part_positifs": round(float(np.mean(y)), 4) if y else None,
                       "proba_moyenne_views": round(float(np.mean(pv)), 4) if pv else None,
                       "brier_views": bv.brier(y, pv) if y else None, "brier_persistance": bv.brier(y, pp) if y else None,
                       "views_sous_1pct_mais_positif": int(sum(1 for a, c in zip(pv, y) if a < 0.01 and c == 1)),
                       "views_sur_99pct_mais_negatif": int(sum(1 for a, c in zip(pv, y) if a > 0.99 and c == 0))})
    par_an = {}
    for an in ("2022", "2023", "2024", "2025", "2026"):
        L = [l for l in lignes if l["cible"].startswith(an) and l.get("pays")]
        if L:
            par_an[an] = {k: round(float(np.mean([l[k] for l in L])), 4) for k in
                          ("part_positifs", "proba_moyenne_views", "brier_views", "brier_persistance")}
            par_an[an]["colonnes"] = dict(Counter(l["colonne_utilisee"] for l in L))
            par_an[an]["rates_sous_1pct"] = sum(l["views_sous_1pct_mais_positif"] for l in L)
    out = {"objet": "diagnostic VIEWS 2026, sans verdict (demande de l'auteur, 14/12, 8 h 32)",
           "par_an": par_an, "par_mois": lignes,
           "publications_connues": len(pubs_brutes)}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(par_an, ensure_ascii=False))
    for l in lignes:
        if l["cible"] >= "2025-07":
            print({k: l.get(k) for k in ("cible", "publication", "sortie", "colonne_utilisee", "pays", "part_positifs",
                                         "proba_moyenne_views", "brier_views", "brier_persistance",
                                         "views_sous_1pct_mais_positif")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
