import collecte_coinbase as cc


def test_ordre_des_colonnes_coinbase():
    r = cc.bougies([[1733788800, 95000.0, 101000.0, 97000.0, 99000.0, 1234.5]])
    assert r == [{"jour": "2024-12-10", "ouverture": 97000.0, "haut": 101000.0, "bas": 95000.0, "cloture": 99000.0}]
    assert cc.bougies({"message": "erreur"}) == []


def test_fenetres_de_300_jours_au_plus():
    f = list(cc.fenetres("2020-01-01", "2021-12-31"))
    assert f[0] == ("2020-01-01", "2020-10-26") and f[-1][1] == "2021-12-31"
    assert all((cc.date.fromisoformat(b) - cc.date.fromisoformat(a)).days <= 299 for a, b in f)
