import banc_familles_etapes as b


def test_groupes():
    assert b.groupe("Will Israel strike Iran before June?") == "conflit"
    assert b.groupe("Will X win the 2026 election?") == "elections_maintien"
    assert b.groupe("Will Bitcoin close above $100k?") is None


def test_holm():
    assert b.holm({"a": 0.001, "b": 0.02, "c": 0.5}) == {"a": True, "b": True, "c": False}
    assert b.holm({"a": 0.03, "b": 0.04}) == {"a": False, "b": False}


def test_resumer_perd_seulement_si_holm():
    ls = [{"groupe": "conflit", "p_M": 0.9, "p_S": 0.1, "issue": 0} for _ in range(25)]
    ls += [{"groupe": "procedures", "p_M": 0.1, "p_S": 0.5, "issue": 0} for _ in range(25)]
    r = b.resumer(ls)
    assert r["perdent"] == ["conflit"] and r["groupes"]["procedures"]["perd"] is False
    assert b.resumer([])["perdent"] == []
