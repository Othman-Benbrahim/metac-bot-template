import csv
import gzip
import random
from datetime import date, timedelta

import pytest

from mise_au_point import juges_humeur as jh


def test_lundis_et_equipes():
    assert "2024-03-11" in jh.lundis_heure_ete() and "2021-03-15" in jh.lundis_heure_ete()
    assert jh.equipes("NEW YORK CITY", "NY") == ("NYG", "NYJ") and jh.equipes("OMAHA", "NE") == ()


@pytest.fixture
def reg(tmp_path, monkeypatch):
    random.seed(3)
    monkeypatch.setattr(jh, "REG", tmp_path)
    monkeypatch.setattr(jh, "TIRAGES", 100)
    meteo, dec = [], []
    d = date(2010, 1, 1)
    chaud = {}
    while d <= date(2025, 12, 31):
        x = 20 + random.gauss(0, 5)
        meteo.append(("NEW YORK", "NY", "USW00094728", d.isoformat(), round(x, 1)))
        chaud[d.isoformat()] = x - 20
        d += timedelta(days=1)
    lundis = jh.lundis_heure_ete()
    d = date(2020, 1, 1)
    while d <= date(2025, 12, 31):
        if d.weekday() < 5:
            for juge in ("A", "B", "C"):
                for _ in range(4):
                    p = 0.5 - 0.02 * chaud[d.isoformat()] - (0.2 if d.isoformat() in lundis else 0)
                    dec.append((d.isoformat(), juge, "NEW YORK", "NY", int(random.random() < p)))
        d += timedelta(days=1)
    with gzip.open(tmp_path / "juges-meteo.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["ville", "etat", "station", "jour", "tmax"]); w.writerows(meteo)
    with gzip.open(tmp_path / "juges-decisions.csv.gz", "wt", newline="") as f:
        w = csv.writer(f); w.writerow(["jour", "juge", "ville", "etat", "accorde"]); w.writerows(dec)
    with open(tmp_path / "juges-nfl.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["jour", "equipe", "resultat"])
        w.writerows([("2021-09-12", "NYG", "defaite"), ("2021-09-19", "NYG", "victoire"), ("2021-09-19", "NYJ", "defaite")])
    return tmp_path


def test_effets_plantes_retrouves(reg):
    R = jh.calculer()
    assert R["au_critere"]["J1_chaleur"]["pente_points_par_degre"] < -1 and R["au_critere"]["J1_chaleur"]["p"] < 0.05
    assert R["au_critere"]["J2_sommeil_heure_ete"]["effet_points"] < -10
    N = jh.lendemains_nfl()[("NEW YORK", "NY")]
    assert N == {"2021-09-13": "defaite"}                     # le 19 : résultats mêlés, écarté
    jh.ecrire(R)
    with pytest.raises(SystemExit):
        jh.ecrire(R)
