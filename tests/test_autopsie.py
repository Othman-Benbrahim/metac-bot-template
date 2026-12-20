import json

import autopsie as a


def _reg(tmp_path):
    r = tmp_path / "registre"
    r.mkdir()
    (r / "issues.jsonl").write_text(json.dumps({"question_id": "1", "issue": 1}) + "\n" + json.dumps({"question_id": "2", "issue": 0}) + "\n")
    lignes = [{"question_id": "1", "p_poste": "0.2", "titre": "Will X happen?", "date_information": "2026-11-20",
               "resolution_prevue": "2026-11-30", "commentaire": "Starting point: share of YES among similar resolved questions: 0.129.\nreasons"},
              {"question_id": "1", "p_poste": "0.3", "titre": "Will X happen?", "date_information": "2026-11-25",
               "resolution_prevue": "2026-11-30", "commentaire": "Starting point: share of YES among similar resolved questions: 0.129."},
              {"question_id": "2", "p_poste": "0.6", "titre": "Will Y?", "mode": "test_questions"},
              {"question_id": "3", "p_poste": "0.5", "titre": "Ouverte"}]
    (r / "journal-bot.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lignes))
    return r


def test_selection_et_scores(tmp_path):
    r = _reg(tmp_path)
    L = a.a_autopsier(r)
    assert [x["question_id"] for x in L] == ["1"] and L[0]["p_poste"] == 0.3 and L[0]["previsions"] == 2   # essai exclu ; p_poste en nombre depuis 2026-12-17 (valeur_postee)
    assert a.reference(L[0]["commentaire"]) == 0.129
    sc = a.scores(0.3, 1, 0.129)
    assert sc["gain_sur_reference"] > 0 and sc["reference_origine"] == "taux de base annoncé"
    assert a.scores(0.9, 0, None)["reference"] == 0.5 and a.scores(0.9, 0, None)["gain_sur_reference"] < 0


def test_principal(tmp_path, monkeypatch):
    r = _reg(tmp_path)
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    vus = []

    def appel(modele, messages, env):
        vus.append(messages[1]["content"])
        return json.dumps({"cause": "information_manquante", "explication": "Le vote a eu lieu.", "fait_decisif": "vote",
                           "fait_dans_la_justification": "non", "qualite_raisonnement": "moyenne",
                           "pistes": [{"type": "recherche", "piste": "chercher l'agenda"}, {"type": "x", "piste": "y"}]}), 10, 5
    chercher = lambda t, j: {"resultats": [{"titre": "X happened", "url": "https://n/1", "domaine": "n", "publie": "2026-11-29"}]}  # noqa: E731
    out = a.principal(10, r, appel, chercher)
    assert out["nouvelles_autopsies"] == 1 and "OUI" in vus[0] and "X happened" in vus[0]
    l = json.loads((r / "autopsies.jsonl").read_text().splitlines()[0])
    assert l["cause"] == "information_manquante" and l["pistes"][1]["type"] == "autre" and l["apres_coup"][0]["url"] == "https://n/1"
    assert json.loads((r / "autopsies-bilan.json").read_text())["causes"]["information_manquante"]["n"] == 1
    assert a.principal(10, r, appel, chercher)["nouvelles_autopsies"] == 0                   # pas deux fois


def test_malchance_refusee_quand_un_mecanisme_a_lache():
    import autopsie
    x = {"date_information": "2026-11-26", "resolution_prevue": "2026-12-16", "p_poste": 0.08, "issue": 1}
    a = autopsie.corriger_cause({"cause": "malchance", "date_fait_decisif": "2026-12-01"}, x, [])
    assert a["cause"] == "pas_de_mise_a_jour" and a["cause_modele"] == "malchance"
    a = autopsie.corriger_cause({"cause": "malchance", "date_fait_decisif": ""}, x, ["2026-12-09 FOMC"])
    assert a["cause"] == "decision_programmee_negligee"
    # bonne côté : la décision programmée n'accuse pas la prévision
    a = autopsie.corriger_cause({"cause": "malchance"}, {**x, "issue": 0}, ["2026-12-09 FOMC"])
    assert a["cause"] == "malchance"
    # fait décisif antérieur à la prévision : pas un défaut de mise à jour
    a = autopsie.corriger_cause({"cause": "malchance", "date_fait_decisif": "2026-11-20"}, x, [])
    assert a["cause"] == "malchance"
    # « bonne_prevision » du mauvais côté avec une décision programmée (cas de la Fed, 28 % sur un oui)
    a = autopsie.corriger_cause({"cause": "bonne_prevision", "date_fait_decisif": "2026-12-09"},
                                {**x, "p_poste": 0.28}, ["2026-12-09 FOMC"])
    assert a["cause"] == "decision_programmee_negligee" and a["cause_modele"] == "bonne_prevision"
    # « bonne_prevision » du bon côté : gardée
    assert autopsie.corriger_cause({"cause": "bonne_prevision", "date_fait_decisif": "2026-12-01"},
                                   {**x, "issue": 0}, ["d"])["cause"] == "bonne_prevision"
    # une autre cause du modèle n'est jamais touchée
    assert autopsie.corriger_cause({"cause": "mauvaise_lecture"}, x, ["d"])["cause"] == "mauvaise_lecture"


def test_bilan_garde_la_derniere_autopsie():
    import autopsie
    b = autopsie.bilan([
        {"question_id": "1", "cause": "malchance", "gain_sur_reference": -10, "pistes": []},
        {"question_id": "1", "cause": "pas_de_mise_a_jour", "gain_sur_reference": -10, "pistes": []}])
    assert "malchance" not in str(b.get("causes", b)) or b["causes"].get("malchance", 0) == 0


def test_derniere_autopsie_et_cause_coherente():
    """2026-12-20 : une autopsie par question (la plus récente) ; « bonne_prevision » refusée sous la référence."""
    import autopsie as au
    L = [{"question_id": "1", "autopsie_le": "2026-12-12T10:29Z", "cause": "malchance", "gain_sur_reference": 83.1},
         {"question_id": "1", "autopsie_le": "2026-12-12T20:27Z", "cause": "decision_programmee_negligee",
          "gain_sur_reference": 83.1},
         {"question_id": "2", "autopsie_le": "2026-12-13T10:00Z", "cause": "bonne_prevision", "gain_sur_reference": -26.7}]
    d = {x["question_id"]: x for x in au.dernieres(L)}
    assert d["1"]["cause"] == "decision_programmee_negligee"
    assert d["2"]["cause"] == "sous_la_reference" and d["2"]["cause_modele"] == "bonne_prevision"
    assert au.cause_coherente({"cause": "bonne_prevision", "gain_sur_reference": 5})["cause"] == "bonne_prevision"
    assert au.cause_coherente({"cause": "bonne_prevision", "gain_sur_reference": -5, "p_poste": 0.8,
                               "issue": 0})["cause"] == "inconnu"            # mauvais côté : pas « sous la référence »
    assert "sous_la_reference" in au.CAUSES
    assert "première prévision" in au.REGLES.lower() or "PREMIÈRE" in au.REGLES
