import csv
import math
import random
from datetime import date, timedelta

import pytest

from mise_au_point import marches_humeur as mh


def test_changements_heure():
    assert mh.changements_heure(2024) == [date(2024, 3, 10), date(2024, 11, 3)]
    assert mh.changements_heure(2005) == [date(2005, 4, 3), date(2005, 10, 30)]


def test_nuit_et_saisons():
    assert 14.5 < mh.nuit("2020-12-21", 40.7) < 15.5 and 8.5 < mh.nuit("2020-06-21", 40.7) < 9.5
    assert mh.automne_hiver("2020-01-15") and not mh.automne_hiver("2020-06-15") and mh.automne("2020-10-01")


@pytest.fixture
def reg(tmp_path, monkeypatch):
    random.seed(1)
    monkeypatch.setattr(mh, "REG", tmp_path)
    monkeypatch.setattr(mh, "TIRAGES", 50)
    monkeypatch.setattr(mh, "PERMUTATIONS", 200)
    d, prix, lignes, pl = date(2003, 1, 1), {"NASDAQCOM": 100.0, "NIKKEI225": 100.0, "SP500": 100.0}, [], []
    while d < date(2024, 1, 1):
        if d.weekday() < 5:
            pluie = random.random() < 0.3
            for s in prix:
                prix[s] *= math.exp(random.gauss(0, 0.01) - (0.003 if pluie else 0))
                lignes.append((s, d.isoformat(), prix[s]))
            pl += [("new_york", d.isoformat(), 5.0 if pluie else 0.0), ("tokyo", d.isoformat(), 5.0 if pluie else 0.0)]
        d += timedelta(days=1)
    for nom, ent, L in [("humeur-indices.csv", ["serie", "jour", "valeur"], lignes),
                        ("humeur-meteo.csv", ["point", "jour", "pluie_mm"], pl)]:
        with open(tmp_path / nom, "w", newline="") as f:
            w = csv.writer(f); w.writerow(ent); w.writerows(L)
    with open(tmp_path / "humeur-japon-matchs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral"])
        for j, a, s in [("2022-11-23", "Germany", "2-1"), ("2022-11-27", "Costa Rica", "0-1"), ("2022-12-01", "Spain", "2-1"),
                        ("2022-12-05", "Croatia", "1-1"), ("2018-06-28", "Poland", "0-1")]:
            w.writerow([j, "Japan", a, s.split("-")[0], s.split("-")[1], "FIFA World Cup", "TRUE"])
    with open(tmp_path / "humeur-japon-tirs.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "home_team", "away_team", "winner"]); w.writerow(["2022-12-05", "Japan", "Croatia", "Croatia"])
    return tmp_path


def test_pluie_detectee_et_eliminations(reg):
    r = mh.essai_pluie("NASDAQCOM", "new_york", "2004-01-01")
    assert r["effet"] < 0 and r["p"] < 0.05
    E = mh.eliminations("2008-01-01")
    assert [e["adversaire"] for e in E] == ["Croatia"]       # défaite en poule (Pologne 2018) écartée


def test_une_seule_passe(reg):
    R = mh.calculer()
    assert set(R["au_critere"]) == {"M1_pluie_new_york_nasdaq", "M2_pluie_tokyo_nikkei", "M3_changement_heure_nasdaq",
                                    "M4_nuits_nasdaq", "M4_nuits_nikkei", "M5_eliminations_japon_nikkei"}
    mh.ecrire(R)
    with pytest.raises(SystemExit):
        mh.ecrire(R)
