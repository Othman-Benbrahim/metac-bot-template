import importlib
import sys
from datetime import date, timedelta

import pytest

sys.path.insert(0, "serveur")
api = importlib.import_module("recherche_api")


def test_valider_apport():
    futur = (date.today() + timedelta(days=40)).isoformat()
    x = api.valider_apport({"cible": "noeud:ormuz:blocus", "type": "evolution", "valeur": "s_intensifie"})
    assert x["echeance"] == (date.today() + timedelta(days=30)).isoformat()
    assert api.valider_apport({"cible": "hyp:banque-centrale", "type": "chiffre", "valeur": 70,
                               "texte": "La Fed baisse ses taux en janvier", "echeance": futur})["valeur"] == 70
    assert api.valider_apport({"cible": "hyp:x", "type": "statut", "statut_propose": "rejetee", "texte": "vu le banc"})
    for mauvais in ({"cible": "rien", "type": "commentaire", "texte": "abc"},
                    {"cible": "noeud:a", "type": "statut", "statut_propose": "rejetee", "texte": "raison"},   # pas une hypothèse
                    {"cible": "hyp:a", "type": "chiffre", "valeur": 120, "texte": "énoncé assez long", "echeance": futur},
                    {"cible": "hyp:a", "type": "chiffre", "valeur": 50, "texte": "énoncé assez long", "echeance": "2020-01-01"},
                    {"cible": "noeud:a", "type": "evolution", "valeur": "monte"}):
        with pytest.raises((ValueError, AssertionError)):
            api.valider_apport(mauvais)


def test_lire_apports(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "APPORTS", tmp_path / "a.jsonl")
    assert api.lire_apports() == []
    (tmp_path / "a.jsonl").write_text('{"id": "1"}\nmauvais\n')
    assert api.lire_apports() == [{"id": "1"}]
