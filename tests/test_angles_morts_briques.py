"""Rapport des angles morts des briques (2026-12-18)."""
import json

import angles_morts_briques as am


def test_forme():
    assert am.forme("How many earthquakes will occur?", "numerique") == "comptage"
    assert am.forme("When will GPT-6 be released?", "date") == "date d'un événement"
    assert am.forme("What will Moderna's closing stock price be?", "numerique") == "prix ou rendement"
    assert am.forme("Will it snow in Paris on Christmas?", "binaire") == "météo"
    assert am.forme("Will the sky be green?", "binaire") == "autre"


def test_etat_brique():
    assert am.etat_brique({"bras_poste": "B"}, "binaire") == ("servie", "oui/non")
    assert am.etat_brique({"bras_poste": "M"}, "binaire") == ("aucune", None)
    assert am.etat_brique({"fourchette_prix": {"actif": "taux DGS10"}}, "numerique") == ("servie", "taux DGS10")
    assert am.etat_brique({"fourchette_prix": "{'actif': 'CBBTCUSD'}"}, "numerique") == ("servie", "CBBTCUSD")
    assert am.etat_brique({"brique_ecartee": "comptage"}, "numerique") == ("écartée", "comptage")
    assert am.etat_brique({"comptage": {"valeurs": [1, 2], "motif": None}}, "numerique") == ("servie", "comptage")
    assert am.etat_brique({"comptage": {"valeurs": [], "motif": "trop peu"}}, "numerique") == ("aucune", None)
    assert am.etat_brique({"indicateur_ombre": {}}, "numerique")[0] == "ombre"


def test_construire(tmp_path, monkeypatch):
    monkeypatch.setattr(am, "REG", tmp_path)
    lignes = [
        {"question_id": 1, "titre": "How many US banks will fail in January 2027?", "type": "numerique",
         "resolution_prevue": "2027-02-01", "date_information": "2026-12-19", "bras_poste": "A"},
        {"question_id": 2, "titre": "How many US banks will fail in December 2026?", "type": "numerique",
         "resolution_prevue": "2027-01-01", "date_information": "2026-11-30", "bras_poste": "A"},
        {"question_id": 3, "titre": "What will the average new forecasters per day be?", "type": "numerique",
         "resolution_prevue": "2027-01-01", "date_information": "2026-12-19", "bras_poste": "A"},
        {"question_id": 4, "titre": "Old resolved question", "type": "numerique",
         "resolution_prevue": "2026-12-01", "date_information": "2026-11-01", "bras_poste": "A"},
        {"question_id": 5, "titre": "Test", "type": "numerique", "mode": "test_questions",
         "resolution_prevue": "2027-01-01", "date_information": "2026-12-19", "bras_poste": "A"},
    ]
    (tmp_path / "journal-autres.jsonl").write_text("\n".join(json.dumps(l) for l in lignes) + "\n", encoding="utf-8")
    monkeypatch.setattr(am, "reconnue", lambda t, ty, j="", e="": ["comptage"] if t.startswith("How many") else [])
    r = am.construire("2026-12-19")
    assert r["questions_ouvertes"] == 3
    assert [p["question_id"] for p in r["reconnues_sans_servir"]] == ["1"]          # brique en service, rien servi
    assert [p["question_id"] for p in r["reconnues_depuis_la_prevision"]] == ["2"]  # prévue avant la brique
    assert r["non_couvertes"][0]["questions"] == 1
