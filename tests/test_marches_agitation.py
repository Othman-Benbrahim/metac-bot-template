import pytest

from mise_au_point import marches_agitation as ma
from mise_au_point import marches_bots as mb
from tests.test_marches_bots import reg  # noqa: F401  (même jeu de données fabriqué)


def test_epreuve_et_une_seule_passe(reg, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ma, "TIRAGES", 40)
    R = ma.epreuve()
    assert set(R["parametres_figes"]) == set(mb.PERIODES) and R["critere"]["questions"] > 1000
    assert all(set(p["nu"]) == {"7", "30", "90"} for p in R["parametres_figes"].values())
    ma.ecrire("marches-agitation.json", R)
    with pytest.raises(SystemExit):
        ma.ecrire("marches-agitation.json", R)


def test_confirmation_refusee_avant_la_date():
    with pytest.raises(SystemExit):
        ma.confirmation()
