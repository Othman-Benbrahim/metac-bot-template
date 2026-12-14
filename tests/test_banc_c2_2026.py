import csv

import numpy as np

import banc_c2_2026 as b
import banc_conflit_pays_mois as bc


def test_panneaux_sources_par_periode(tmp_path, monkeypatch):
    f = tmp_path / "u.csv"
    cols = ["pays_source", "iso3", "code_pays", "mois", "source", "evenements", "somme", "somme_categorie_1",
            "somme_categorie_2", "somme_categorie_3"]
    lignes = [
        ["A", "AAA", "1", "2025-12", "historique", 1, 30, 30, 0, 0],
        ["A", "AAA", "1", "2025-12", "cumul_annee", 1, 999, 999, 0, 0],   # provisoire avant 2026 : ignoré
        ["A", "AAA", "1", "2026-01", "historique", 1, 999, 999, 0, 0],    # définitif en 2026 : ignoré (partie A)
        ["A", "AAA", "1", "2026-01", "cumul_annee", 1, 40, 40, 0, 0],
        ["A", "AAA", "1", "2026-02", "mois", 1, 5, 2, 3, 0],
    ]
    with f.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(cols)
        w.writerows(lignes)
    monkeypatch.setattr(bc, "UCDP", f)
    fin = b.fin_donnees()
    assert fin == bc.mois_index("2026-02")
    M = b.panneaux(["AAA"], {}, fin)
    j = lambda m: bc.mois_index(m) - b.DEBUT
    assert M["sb"][0, j("2025-12")] == 30 and M["sb"][0, j("2026-01")] == 40 and M["sb"][0, j("2026-02")] == 2
    assert M["tot"][0, j("2026-02")] == 5


def test_intervalle_reproductible():
    d = {"A": [0.1, -0.1], "B": [0.0, 0.2], "C": [-0.05]}
    assert b.intervalle(d) == b.intervalle(d)
    m, lo, hi = b.intervalle(d)
    assert lo <= m <= hi and abs(m - np.mean([0.1, -0.1, 0.0, 0.2, -0.05])) < 1e-12


def test_panneaux_prevision_definitif_puis_provisoire(tmp_path, monkeypatch):
    f = tmp_path / "u.csv"
    with f.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["pays_source", "iso3", "code_pays", "mois", "source", "evenements", "somme", "somme_categorie_1",
                    "somme_categorie_2", "somme_categorie_3"])
        w.writerows([["A", "AAA", "1", "2026-06", "historique", 1, 7, 7, 0, 0],
                     ["A", "AAA", "1", "2026-06", "cumul_annee", 1, 99, 99, 0, 0],
                     ["A", "AAA", "1", "2026-07", "mois", 1, 3, 3, 0, 0]])
    monkeypatch.setattr(bc, "UCDP", f)
    M = b.panneaux(["AAA"], {}, b.fin_donnees(), None)
    j = lambda m: bc.mois_index(m) - b.DEBUT
    assert M["sb"][0, j("2026-06")] == 7 and M["sb"][0, j("2026-07")] == 3
    assert b.mois_manquants(bc.mois_index("2026-07"), bc.mois_index("2026-05")) == ["2026-05"]
