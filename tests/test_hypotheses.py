import hypotheses as h


def test_inventaire():
    d = h.construire()
    ids = {x["id"]: x for x in d["hypotheses"]}
    assert "README" not in ids and len(ids) > 150
    assert ids["classe-reference"]["statut"] == "validee_test" and ids["classe-reference"]["source"].startswith("essais")
    assert ids["cartes-ancrees"]["statut"] == "rejetee" and not ids["cartes-ancrees"]["a_verifier"]
    assert ids["banque-centrale"]["en_service"] and ids["banque-centrale"]["branche"] == "domaine/marches-et-statistiques"
    assert all(x["statut"] in h.LIBELLES for x in d["hypotheses"])
    assert not any(x["statut"] == "validee_metaculus" for x in d["hypotheses"])     # aucun effet établi sur le tournoi
