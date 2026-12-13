import csv
import json
from datetime import date, timedelta

import tension_acled as t


def test_cran_seuils():
    passe = [2.0] * 52                      # 8 par fenêtre de 4 semaines
    assert t.cran([2, 2, 2, 2], passe) == 0
    assert t.cran([4, 4, 3, 3], passe) == 1   # 14 : (14+1)/9 = 1,67, hausse de 6
    assert t.cran([5, 5, 4, 4], passe) == 2   # 18 : 19/9 = 2,1
    assert t.cran([10, 10, 10, 10], passe) == 3
    assert t.cran([3, 3, 3, 3], passe) == 0   # hausse de 4 seulement
    assert t.cran([2, 2, 2, 2], [0.0] * 52) == 0   # moins de 10 événements, même partant de zéro
    assert t.cran([5, 5, 5, 5], [2.0] * 10) is None


def _series(f, lignes):
    with f.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["pays", "semaine", "violence", "manifestations", "morts", "region"])
        w.writerows(lignes)


D0 = date(2025, 1, 6)


def s(i):
    return (D0 + timedelta(weeks=i)).isoformat()


def test_crans_fichier(tmp_path):
    f = tmp_path / "series.csv"
    L = []
    for i in range(61):
        L.append(["Calme", s(i), 3, 0, 0, "africa"])
        # monte sur les semaines 56-59 ; la semaine 60 (la plus récente, écartée) est à 0
        L.append(["Monte", s(i), 20 if 56 <= i <= 59 else (0 if i == 60 else 2), 0, 0, "africa"])
        if i >= 30:
            L.append(["Neuf", s(i), 9, 0, 0, "europe"])   # région trop récente
    _series(f, L)
    c, fin, bilan = t.crans(f)
    assert c == {"Calme": 0, "Monte": 3}
    assert fin == s(59)
    assert bilan["regions_en_retard"] == []


def test_region_en_retard_sans_cran(tmp_path):
    f = tmp_path / "series.csv"
    L = []
    for i in range(61):
        L.append(["A", s(i), 3, 0, 0, "africa"])
        if i < 60:                                         # le fichier Asie s'arrête une semaine plus tôt
            L.append(["B", s(i), 3, 0, 0, "asia"])
    _series(f, L)
    c, _, bilan = t.crans(f)
    assert "B" not in c and c == {"A": 0}
    assert bilan["regions_en_retard"] == ["asia"]


def test_semaine_absente_pour_tous_et_nan(tmp_path):
    f = tmp_path / "series.csv"
    L = [["A", s(i), 3, 0, 0, "africa"] for i in range(61) if i != 40]
    L.append(["A", s(40), "nan", 0, 0, "africa"])
    _series(f, L)
    c, fin, bilan = t.crans(f)
    assert fin == s(59) and c == {"A": 0} and bilan["lignes_rejetees"] == 1


def test_anciennes_series_sans_region(tmp_path):
    f = tmp_path / "series.csv"
    with f.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["pays", "semaine", "violence", "manifestations", "morts"])
        w.writerows([["A", s(i), 3, 0, 0] for i in range(61)])
    c, _, bilan = t.crans(f)
    assert c == {} and bilan["sans_region"]


def test_date_acces_et_citation(tmp_path):
    (tmp_path / "resume.json").write_text(json.dumps({"date": "2026-12-08T09:40Z", "refus": None}))
    assert t.date_acces(tmp_path) == "2026-12-08"
    (tmp_path / "resume.json").write_text(json.dumps({"date": "2026-12-15T09:40Z", "refus": "jeton refusé"}))
    assert t.date_acces(tmp_path) is None              # échec et aucun fichier : pas de date inventée
    assert t.citation("2026-12-08") == "ACLED, accessed on 8 December 2026. www.acleddata.com"


def test_region_decalee_et_telechargement_partiel(tmp_path):
    f = tmp_path / "series.csv"
    L = []
    for i in range(61):
        L.append(["A", s(i), 3, 0, 0, "africa"])
        L.append(["C", s(i), 3, 0, 0, "europe"])
        L.append(["B", (D0 + timedelta(weeks=i, days=2)).isoformat(), 3, 0, 0, "asia"])   # datée d'un autre jour
    _series(f, L)
    c, _, bilan = t.crans(f)
    assert "B" not in c and bilan["regions_decalees"] == ["asia"]
    # deux régions sur trois en retard : rien de publié
    L2 = [["A", s(i), 3, 0, 0, "africa"] for i in range(61)] + [["B", s(i), 3, 0, 0, "asia"] for i in range(60)] \
        + [["C", s(i), 3, 0, 0, "europe"] for i in range(60)]
    _series(f, L2)
    c, fin, bilan = t.crans(f)
    assert c == {} and bilan.get("trop_de_regions_ecartees")
