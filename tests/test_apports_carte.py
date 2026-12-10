import importlib
import sys
from datetime import date, datetime, timedelta, timezone

import pytest

sys.path.insert(0, "serveur")
api = importlib.import_module("recherche_api")


def test_valider_apport():
    auj = datetime.now(timezone.utc).date()      # même horloge que le code (UTC) : le test échouait entre minuit et 1 h
    futur = (auj + timedelta(days=40)).isoformat()
    x = api.valider_apport({"cible": "noeud:ormuz:blocus", "type": "evolution", "valeur": "s_intensifie"})
    assert x["echeance"] == (auj + timedelta(days=30)).isoformat()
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


def test_moment_prive(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(api, "MOMENTS_AUTEUR", tmp_path / "m.json")

    class Faux:
        def __init__(self, corps):
            self.corps, self.reponse = corps, None
        def _corps(self, maxi):
            return self.corps
        def _json(self, code, d):
            self.reponse = (code, d)
    f = Faux({"date": "2027-03-01", "evenement": "Sortie annoncée du modèle X", "famille": "Technologie, lancement",
              "source": "https://exemple.org/annonce", "mots": ["modèle X"]})
    api.Gestion._moment(f)
    assert f.reponse[0] == 200 and json.loads((tmp_path / "m.json").read_text())[0]["certitude"] == "proposée"
    for mauvais in ({"date": "demain", "evenement": "abcdef"}, {"date": "2027-03-01", "evenement": "ab"},
                    {"date": "2027-03-01", "evenement": "abcdef", "source": "pas un lien"}):
        g = Faux(mauvais)
        api.Gestion._moment(g)
        assert g.reponse[0] == 400
