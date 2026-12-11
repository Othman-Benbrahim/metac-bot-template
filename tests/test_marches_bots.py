import csv
import math
import random
from datetime import date, timedelta

import numpy as np
import pytest

from mise_au_point import marches_bots as mb


@pytest.fixture
def reg(tmp_path, monkeypatch):
    random.seed(5)
    monkeypatch.setattr(mb, "REG", tmp_path)
    monkeypatch.setattr(mb, "TIRAGES", 40)
    ind, fred, taux, fin = [], [], [], []
    p = {"NASDAQCOM": 100.0, "NIKKEI225": 100.0}
    d = date(2002, 1, 1)
    y = 4.0
    while d < date(2024, 1, 1):
        if d.weekday() < 5:
            for s in p:
                p[s] *= math.exp(random.gauss(0.0002, 0.01))
                ind.append((s, d.isoformat(), round(p[s], 4)))
            y += random.gauss(0, 0.03)
            taux.append((d.isoformat(), round(y, 3)))
        d += timedelta(days=1)
    c = {"CBBTCUSD": 1000.0, "CBETHUSD": 100.0}
    d = date(2015, 1, 1)
    while d < date(2024, 1, 1):
        for s in c:
            c[s] *= math.exp(random.gauss(0.0, 0.03))
            fred.append((s, d.isoformat(), round(c[s], 4)))
        if d >= date(2019, 9, 1):
            for prod in ("BTCUSDT", "ETHUSDT"):
                fin.append((prod, d.isoformat(), f"{random.gauss(0.0003, 0.0002):.8f}", "binance"))
        d += timedelta(days=1)
    for nom, ent, L in [("humeur-indices.csv", ["serie", "jour", "valeur"], ind), ("fred.csv", ["serie", "jour", "valeur"], fred),
                        ("bots-taux.csv", ["jour", "dgs10"], taux), ("bots-financement.csv", ["produit", "jour", "financement", "source"], fin)]:
        with open(tmp_path / nom, "w", newline="") as f:
            w = csv.writer(f); w.writerow(ent); w.writerows(L)
    return tmp_path


def test_prob_derive():
    N = lambda z: __import__("scipy").stats.norm.cdf(z)   # noqa: E731
    assert mb.prob_derive("touche", 0.1, 0.0, 0.1, N) == pytest.approx(2 * (1 - N(1.0)))
    assert mb.prob_derive("touche", 0.1, 0.05, 0.1, N) > mb.prob_derive("touche", 0.1, 0.0, 0.1, N)
    assert mb.prob_derive("touche", 0.1, 0.2, 0.1, N) == 1.0


def test_calcul_complet_et_une_seule_passe(reg):
    R = mb.calculer()
    A = R["partie_a"]
    assert len(A) == 17 and all("p_holm" in v for v in A.values())
    assert {v["sens_attendu"] for v in A.values()} == {"positif", "negatif"}
    assert A["A4_reequilibrage_NASDAQCOM"]["sens_attendu"] == "negatif" and A["A4_reequilibrage_NASDAQCOM"]["n"] > 50
    assert R["partie_b"]["questions"] > 1000
    mb.ecrire(R)
    with pytest.raises(SystemExit):
        mb.ecrire(R)
