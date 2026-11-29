"""Banc GPR × queues du pétrole (préenregistrement gpr-queues-petrole.md) : décalage, étiquettes, choix de β."""
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import banc_gpr_petrole as b


def jours(debut, n):
    d = date.fromisoformat(debut)
    return [(d + timedelta(days=i)).isoformat() for i in range(n)]


def test_rapport_ne_regarde_pas_vers_l_avant():
    g = {j: 100.0 for j in jours("2020-01-01", 400)}
    r0 = b.rapport(g, "2021-01-20", 365, True)
    for j in jours("2021-01-13", 8):            # pic dans les 8 derniers jours avant l'origine : invisible
        g[j] = 1000.0
    assert r0 == b.rapport(g, "2021-01-20", 365, True) == 1.0
    g["2021-01-12"] = 800.0                      # dans la fenêtre courte (close 8 jours avant)
    assert b.rapport(g, "2021-01-20", 365, True) > 1.0


def test_origines_etiquettes():
    pts = [(j, 100.0) for j in jours("2020-01-01", 60)]
    pts[b.FEN + 3] = (pts[b.FEN + 3][0], 120.0)  # pic dans la fenêtre de la première origine
    o = b.origines(pts)[0]
    assert o["y"]["touche_haut"] == 1 and o["y"]["date_haut"] == 0 and o["y"]["touche_bas"] == 0
    assert o["grand_mouvement"]


def test_beta_positif_quand_la_volatilite_suit_le_gpr():
    rnd = random.Random(1)
    js = jours("2015-01-01", 4000)
    g = {j: (300.0 if (i // 120) % 2 else 80.0) for i, j in enumerate(js)}   # régimes de 120 jours
    p, pts = 60.0, []
    for i, j in enumerate(js):
        regime = g[js[max(0, i - 10)]]
        p *= math.exp(rnd.gauss(0, 0.004 if regime < 100 else 0.03))
        pts.append((j, p))
    os_ = b.origines(pts)
    for o in os_:
        o["r"] = b.rapport(g, o["jour"], 365, True)
    e = b.evaluer(os_, "r")
    assert e["beta"] > 0 and e["n_test"] > 0 and "intervalle_90" in e


def test_beta_nul_sans_test():
    js = jours("2015-01-01", 3000)
    rnd = random.Random(2)
    p, pts = 60.0, []
    for j in js:
        p *= math.exp(rnd.gauss(0, 0.02))
        pts.append((j, p))
    os_ = b.origines(pts)
    for o in os_:
        o["r"] = 1.0                              # GPR constant : β sans effet, le plus petit (0) est retenu
    e = b.evaluer(os_, "r")
    assert e["beta"] == 0 and e["atteint"] is False


def test_lire_gpr():
    import pytest
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"DAY": [19850101, 19850102, None], "GPRD": [120.5, None, 3.0], "event": ["", "", ""]})
    assert b.lire_gpr(df) == {"1985-01-01": 120.5}
