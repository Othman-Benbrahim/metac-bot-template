import pytest

from mise_au_point import marches_bots_combinaisons as mc
from tests.test_marches_bots import reg  # noqa: F401  (jeu de données fabriqué)


def test_nombre_de_combinaisons():
    assert [len(mc.combinaisons(n)) for n in ("NASDAQCOM", "NIKKEI225", "CBBTCUSD", "CBETHUSD")] == [89, 44, 179, 179]
    assert all(len([v for v in d if v.startswith("tendance")]) <= 1 for d, _ in mc.combinaisons("CBBTCUSD"))


def test_calcul_et_une_seule_passe(reg, monkeypatch):  # noqa: F811
    monkeypatch.setattr(mc, "TIRAGES", 30)
    # 2026-12-13 (profilage) : 6 combinaisons par catégorie suffisent à vérifier le calcul et l'unique passage
    # (le nombre de combinaisons est vérifié à part, test_nombre_de_combinaisons)
    toutes = mc.combinaisons
    monkeypatch.setattr(mc, "combinaisons", lambda n: toutes(n)[:6])
    monkeypatch.setattr(mc, "PERIODES", {"NIKKEI225": mc.PERIODES["NIKKEI225"], "CBETHUSD": mc.PERIODES["CBETHUSD"]})
    R = mc.calculer()
    for v in R["categories"].values():
        assert v["retenue"] == v["classement_selection_10_premieres_montre"][0] and "p_holm" in v
    mc.ecrire(R)
    with pytest.raises(SystemExit):
        mc.ecrire(R)
