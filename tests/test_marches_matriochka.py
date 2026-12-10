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
