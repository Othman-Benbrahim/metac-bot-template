"""Étalon VIEWS (preenregistrements/etalon-views.md)."""
import csv
import gzip

import banc_views as bv


def test_choisir_publications():
    P = bv.choisir_publications([{"publication": "a", "donnees_jusqu_a": "2024-05", "sortie": "2024-06-10"},
                                 {"publication": "b", "donnees_jusqu_a": "2024-05", "sortie": "2024-06-20"},
                                 {"publication": "c", "donnees_jusqu_a": "2024-06", "sortie": "2024-07-10"}])
    assert P["2024-05"]["publication"] == "b" and P["2024-06"]["publication"] == "c"


def test_lire_dich(tmp_path):
    f = tmp_path / "x.csv.gz"
    with gzip.open(f, "wt", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["pays", "mois", "colonne", "valeur"])
        w.writerows([["SYR", "2024-06", "main_dich", "0.9"], ["SYR", "2024-06", "main_mean", "300"],
                     ["SYR", "2024-07", "main_dich", "0.8"], ["MLI", "2024-06", "sc_cm_sb_dich_main", "0.4"]])
    assert bv.lire_dich(f, "2024-06") == {"SYR": 0.9, "MLI": 0.4}


def test_intervalle_et_verdict():
    m, lo, hi = bv.intervalle({"A": [-0.01, -0.02], "B": [-0.01], "C": [-0.03, 0.0]})
    assert m < 0 and lo <= m <= hi and hi < 0.001
    assert bv.verdict(-0.001) == "meilleure" and bv.verdict(0.001) == "tient la route" and bv.verdict(0.01) == "ne tient pas"
    assert bv.mois_str(2024 * 12 + 5) == "2024-06"
