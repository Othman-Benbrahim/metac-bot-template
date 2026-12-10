import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import marches_matriochka as mm  # noqa: E402


def test_continuite_baisse_la_touche_seulement():
    sans = mm.proba_base("touche", 0.05, 0.1, 0.01, None, False)
    avec = mm.proba_base("touche", 0.05, 0.1, 0.01, None, True)
    assert avec < sans
    assert mm.proba_base("date", 0.05, 0.1, 0.01, None, True) == mm.proba_base("date", 0.05, 0.1, 0.01, None, False)
    assert mm.proba_base("touche", -0.05, 0.1, 0.01, None, True) < mm.proba_base("touche", -0.05, 0.1, 0.01, None, False)


def test_recalage_identite_et_ajustement():
    assert abs(mm.recaler(0.7, (0.0, 1.0)) - 0.7) < 1e-12
    qs = [{"c1": 0.8, "y": int(i % 10 < 6)} for i in range(400)]
    a, b = mm.ajuster_ab(qs)
    assert abs(mm.recaler(0.8, (a, b)) - 0.6) < 0.02


def test_couche_gardee_seulement_si_elle_bat_le_parent():
    reg, sel = [], []
    for fam, vrai in (("crypto", 0.5), ("indices", 0.8)):
        for m in range(1, 13):
            for i in range(30):
                q = {"famille": fam, "actif": fam + "X", "forme": "touche", "h": 7, "mois": f"2021-{m:02d}", "c1": 0.8,
                     "y": int(i < 30 * vrai)}
                reg.append(dict(q, mois=f"2019-{m:02d}"))
                sel.append(q)
    ch = mm.choisir_couches(reg, sel)
    gardees = {"/".join(map(str, k)) for k in ch["gardees"]}
    assert "tous/crypto" in gardees and "tous/indices" in gardees


def test_brique_continuite_branchee_identique_au_banc():
    import math
    import seuils_prix as sp
    s0, k, sig, t = 100.0, 110.0, 0.5, 30 / 365
    for nu, N in ((None, 252), (5.0, 365)):
        st = sig * math.sqrt(t)
        banc = mm.proba_base("touche", math.log(k / s0), st, sig / math.sqrt(N), nu, True)
        brique = sp.p_atteint_avant(s0, k, sig, t, nu, N)
        assert abs(banc - brique) < 1e-12
    assert sp.p_atteint_avant(s0, k, sig, t) > sp.p_atteint_avant(s0, k, sig, t, None, 252)


def test_continuite_seulement_si_jugee_a_la_cloture():
    import seuils_prix as sp
    assert sp.JUGE_A_LA_CLOTURE.search("Will Bitcoin close above $120,000 on any day before March?")
    assert not sp.JUGE_A_LA_CLOTURE.search("Will Bitcoin reach $120,000 before March?")
