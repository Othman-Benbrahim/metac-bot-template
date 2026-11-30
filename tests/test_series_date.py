"""Brique « série à une date » : pas de regard vers l'avant, saison, bornes, couverture sur une marche aléatoire."""
import random
from datetime import date, timedelta

import series_date as sd


def serie(n, pas=1, graine=1, saison=0.0):
    rnd = random.Random(graine)
    d, x, out = date(2000, 1, 1), 100.0, []
    for i in range(n):
        x += rnd.gauss(0, 1) + saison * (1 if d.month in (3, 4, 5) else -0.3)
        out.append((d, x))
        d += timedelta(days=pas)
    return out


def test_pas_de_regard_vers_l_avant():
    pts = serie(4000)
    d0 = pts[3000][0]
    avant = sd.centiles(pts, d0, 30, "MORTGAGE30US")
    futur = pts[:3001] + [(d, x + 1000) for d, x in pts[3001:]]          # tout change après d₀
    assert sd.centiles(futur, d0, 30, "MORTGAGE30US") == avant


def test_fenetre_saisonniere_et_bornes():
    pts = [(d, 37.0) for d, _ in serie(6000, pas=7)]
    c = sd.centiles(pts, pts[-1][0], 30, "suisse_regions_tres_sec_plus")
    assert c and all(0 <= v <= 38 for _, v in c)
    printemps = serie(9000, saison=0.5)
    d0 = next(d for d, _ in reversed(printemps) if d.month == 3 and d.day == 15)
    dv = sd.variations(printemps, d0, 30, True, 3)
    assert sum(dv) / len(dv) > 5          # en mars, la tendance saisonnière de printemps est captée


def test_couverture_proche_de_l_attendu_sur_une_marche_aleatoire():
    pts = serie(5000, graine=3)
    dedans = n = 0
    for i in range(3700, 4900, 7):
        d0 = pts[i][0]
        c = sd.centiles(pts, d0, 30, "MORTGAGE30US")
        y = sd.valeur_au(pts, d0 + timedelta(days=30), 3)
        if c and y is not None:
            n += 1
            dedans += c[0][1] <= y <= c[-1][1]
    assert n > 100 and 0.65 < dedans / n < 0.95


def test_trop_peu_d_historique():
    assert sd.centiles(serie(40), date(2000, 2, 9), 30, "MORTGAGE30US") is None
