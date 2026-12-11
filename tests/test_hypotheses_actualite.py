import hypotheses_actualite as ha


def test_valider_gabarit_garde_les_cibles_connues():
    rep = {"cibles": [{"id": "a:x", "sens": "+"}, {"id": "a:x", "sens": "-"}, {"id": "b:y", "sens": "−"},
                      {"id": "inconnu:z", "sens": "+"}, {"id": "c:w", "sens": "monte"}, "rien"]}
    assert ha.valider_gabarit(rep, {"a:x", "b:y", "c:w"}) == [
        {"id": "a:x", "sens": "+"}, {"id": "b:y", "sens": "-"}, {"id": "c:w", "sens": "?"}]
    assert ha.valider_gabarit({}, {"a:x"}) == []


def test_rattacher_theme_et_mots():
    noeuds = {"f:banques": {"nom": "Banques centrales", "theme": "f", "acteurs": [{"nom": "Federal Reserve (Fed)"}]},
              "f:pluie": {"nom": "Pluie", "theme": "f", "acteurs": []}}
    avec = {"f:banques", "f:pluie"}
    assert ha.rattacher({"id": "theme:f:pluie"}, noeuds, avec, {}) == ["f:pluie"]
    assert ha.rattacher({"id": "theme:f:absent"}, noeuds, avec, {}) == []
    assert ha.rattacher({"id": "moment:x", "nom": "Federal Reserve meeting", "mots": ["Fed"]}, noeuds, avec, {}) == ["f:banques"]
    assert ha.rattacher({"id": "moment:y", "nom": "Élection", "mots": ["vote"]}, noeuds, avec, {}) == []


def test_cle_gabarit():
    assert ha.cle_gabarit({"type": "moment", "famille": "Banque centrale"}, "f:banques") == "f|Banque centrale"
    assert ha.cle_gabarit({"type": "theme"}, "f:banques") == "f"


def test_texte_verts():
    L = {"nom_de": "A", "nom_vers": "B", "sujet": "S", "rapport": 3.0, "gabarit": "f", "serie_de": "x:1",
         "serie_vers": "y:2", "sens": "-", "attendu": "-", "delai": "30 jours", "r_d": -0.41, "r_c": -0.3, "n": [80, 30]}
    t = ha.texte_verts("2026-12-13", [L])
    assert "1. A → B" in t and "sens opposé" in t and "x:1 → y:2" in t
    assert "Aucune nouvelle" in ha.texte_verts("2026-12-13", [])


def test_testable_le_et_proposition():
    from datetime import date
    assert ha.testable_le(48, "semaine", date(2026, 12, 13)) is None
    assert ha.testable_le(40, "semaine", date(2026, 12, 13)) == "2027-02-07"
    p = ha.valider_proposition({"fiche": "f", "compartiment": "C", "identifiant": "X", "url": "https://x.org",
                                "certitude": "haute"})
    assert p["piste_exploitable"] and not p["nouvelle_fiche"]
    assert ha.valider_proposition({"compartiment": "C", "url": "http://x"})["piste_exploitable"] is False
    assert ha.valider_proposition({"fiche": "f"}) is None


def test_relire_gabarit_garde_et_retire():
    gab = {"cibles": [{"id": "a:x", "sens": "+"}, {"id": "b:y", "sens": "?"}], "exemple": "S"}
    agent = lambda m, c: {"cibles": [{"id": "a:x", "garde": True}, {"id": "b:y", "garde": False}]}   # noqa: E731
    assert ha.relire_gabarit("f", gab, {}, {}, None, False, agent) == [{"id": "a:x", "sens": "+"}]
    assert ha.relire_gabarit("f", gab, {}, {}, None, True, lambda m, c: {}) is None
