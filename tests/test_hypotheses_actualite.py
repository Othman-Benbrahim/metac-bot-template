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


def test_verifier_source_choisit_dans_la_recherche():
    import hypotheses_actualite as ha
    pr = {"fiche": "energie-mondiale", "compartiment": "Pétrole russe", "serie": "inventée", "source": "x",
          "identifiant": "y", "url": "https://www.reuters.com/data/indice-invente", "certitude": "haute",
          "nouvelle_fiche": False, "piste_exploitable": True}
    res = {"resultats": [{"titre": "Russia fossil tracker", "url": "https://energyandcleanair.org/russia-tracker",
                          "domaine": "energyandcleanair.org", "publie": "2026-12-01"}]}
    ok = ha.verifier_source(pr, {"nom": "pétrole russe"}, None, "2026-12-14", chercher=lambda q, j: res,
                            demander=lambda m, c: {"choix": 1, "serie": "Revenus fossiles russes", "debut": "2022",
                                                   "pas": "jour", "acces": "libre"}, verifier=lambda u: None)
    assert ok["piste_exploitable"] and ok["url"] == "https://energyandcleanair.org/russia-tracker" and "reuters" not in ok["url"]
    vix = ha.verifier_source(pr, {"nom": "x"}, None, "2026-12-14", chercher=lambda q, j: res,
                             demander=lambda m, c: {"choix": 1, "serie": "Global volatility index", "debut": "2010",
                                                    "acces": "libre"}, verifier=lambda u: None)
    assert not vix["piste_exploitable"] and "volatilité" in vix["raison_source"]
    rien = ha.verifier_source(pr, {"nom": "x"}, None, "2026-12-14", chercher=lambda q, j: {"resultats": []},
                              demander=lambda m, c: None, verifier=lambda u: None)
    assert not rien["piste_exploitable"] and rien["url"] == ""
    assert "aucune sûre (aucun résultat de recherche)" in ha.texte_propositions("2026-12-13", [{**rien, "sujet": "x"}])


def test_sujets_venus_des_questions_possibles(tmp_path):
    """Ajout validé par l'auteur le 2026-12-13 à 16 h 08 : seuil (nouveaux épisodes, 7 jours) et calendrier (dernière liste)."""
    import json
    from datetime import date

    import hypotheses_actualite as ha

    def liste(jour, possibles):
        (tmp_path / f"{jour}.json").write_text(json.dumps({"date": jour, "possibles": possibles}), encoding="utf-8")
    liste("2026-12-01", [{"mecanisme": "seuil", "nouveau": True, "compartiment": "f:vieux", "nom": "Vieux", "mots": []}])
    liste("2026-12-10", [{"mecanisme": "seuil", "nouveau": True, "compartiment": "f:a", "nom": "A", "mots": ["x"]},
                         {"mecanisme": "seuil", "nouveau": False, "compartiment": "f:b", "nom": "B", "mots": []},
                         {"mecanisme": "calendrier", "id": "moment:old", "nom": "Ancien", "mots": []}])
    liste("2026-12-12", [{"mecanisme": "seuil", "nouveau": True, "compartiment": "f:a", "nom": "A", "mots": ["x"]},
                         {"mecanisme": "attention", "id": "e:1", "nom": "Pic", "mots": []},
                         {"mecanisme": "calendrier", "id": "moment:fed", "nom": "FOMC", "mots": ["FOMC"],
                          "famille": "Banque centrale", "jusquau": "2026-12-17"}])
    S = ha.sujets_possibles(date(2026, 12, 13), tmp_path)
    assert [(s["id"], s["origine"]) for s in S] == [("theme:f:a", "seuil"), ("moment:fed", "calendrier")]
    assert S[0]["date"] == "2026-12-12" and S[1]["type"] == "moment" and S[1]["famille"] == "Banque centrale"
    assert ha.rattacher(S[0], {"f:a": {"nom": "A"}}, {"f:a"}, {}) == ["f:a"]
