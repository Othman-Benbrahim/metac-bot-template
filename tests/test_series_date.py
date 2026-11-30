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


def test_branchement_grand_lac_sale(monkeypatch):
    """0.10.525 : titre, bras, échelle de la question, horizon maximal, observations antérieures au jour seulement."""
    pts = [(d, 4190.0 + 0.001 * i) for i, (d, _) in enumerate(serie(9000))]
    pts = [(date(2026, 11, 28) - timedelta(days=len(pts) - 1 - i), x) for i, (_, x) in enumerate(pts)]
    monkeypatch.setattr(sd, "_series_publiques", lambda: {"grand_lac_sale_sud_ft": pts, "grand_lac_sale_nord_ft": pts})
    t = "What will be the water level of the Great Salt Lake on December 31, 2026?"
    r = sd.fourchette_serie(t, "2026-11-30", "2026-12-31", 4185, 4200)
    assert r and r["serie"] == "grand_lac_sale_sud_ft" and r["horizon_jours"] == 33
    assert sd.serie_du_titre("Great Salt Lake water level, north arm") == "grand_lac_sale_nord_ft"
    assert sd.serie_du_titre("Will the Great Salt Lake brine shrimp harvest exceed 10 million pounds?") is None
    assert sd.fourchette_serie(t, "2026-11-30", "2026-12-31", 1270, 1285) is None        # question en mètres
    assert sd.fourchette_serie(t, "2026-11-30", "2027-06-30", 4185, 4200) is None        # au-delà de 95 jours
    assert sd.fourchette_serie(t, "2026-11-25", "2026-12-31", 4185, 4200)["date"] < "2026-11-25"


def test_motifs_apres_relecture():
    assert sd.serie_du_titre("What will be the lowest water level of the Great Salt Lake in December 2026?") is None
    assert sd.serie_du_titre("Average Great Salt Lake elevation in 2026?") is None
    assert sd.serie_du_titre("Great Salt Lake surface area in acres on Dec 31?") is None
    assert sd.serie_du_titre("Great Salt Lake (Gunnison Bay) water level on Dec 31?") == "grand_lac_sale_nord_ft"
