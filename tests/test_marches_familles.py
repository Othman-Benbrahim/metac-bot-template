import pytest

from mise_au_point import marches_bots_combinaisons as mc
from mise_au_point import marches_familles as mf
from tests.test_marches_bots import reg  # noqa: F401


def test_quinze_tests():
    assert sum(len(mf.familles(n)) for n in mc.PERIODES) == 15


def test_calcul_et_une_seule_passe(reg, monkeypatch):  # noqa: F811
    monkeypatch.setattr(mc, "TIRAGES", 30)
    monkeypatch.setattr(mc, "PERIODES", {"NASDAQCOM": mc.PERIODES["NASDAQCOM"], "CBBTCUSD": mc.PERIODES["CBBTCUSD"]})
    R = mf.calculer()
    assert R["tests"] == 8 and all("p_holm" in v for F in R["categories"].values() for v in F.values())
    mf.ecrire(R)
    with pytest.raises(SystemExit):
        mf.ecrire(R)
