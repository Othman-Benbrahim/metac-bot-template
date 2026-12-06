import json
import sqlite3
from collections import Counter
from datetime import date

import attention as at
import questions_probables as qp


def test_utiles_et_mots_moment():
    assert at.utiles(["air", "eau", "ECB", "Fed", "nuclear test", "Hezbollah"]) == ["ECB", "Fed", "nuclear test", "Hezbollah"]
    assert at.mots_moment({"famille": "Élection", "mots": "2027 Kenyan general election"}) == ["Kenyan"]


def test_pic_normalise_par_le_volume():
    auj = date(2026, 12, 6)
    j = lambda k: f"2026-12-{6 - k:02d}" if k < 6 else f"2026-11-{30 - (k - 6):02d}"
    sujet = Counter({j(0): 2, j(1): 2, j(2): 1, j(5): 1, j(9): 1})
    assert at.pic(sujet, auj)["pic"]
    vol = Counter({j(k): (50 if k < 3 else 5) for k in range(17)})              # tout l'index a décuplé
    assert not at.pic(sujet, auj, vol)["pic"]
    assert not at.pic(Counter({j(0): 1, j(1): 1}), auj)["pic"]                   # moins de 3 articles


def test_construire_et_ecrire(tmp_path, monkeypatch):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE docs (lien TEXT, titre TEXT, date TEXT, source TEXT, genre TEXT, titre_fr TEXT)")
    S = [{"id": "moment:a", "type": "moment", "nom": "réunion de la BCE", "mots": ["ECB"], "date": "2026-12-17",
          "famille": "Banque centrale", "source_resolution": "communiqué", "origine": "calendrier officiel (BCE)"},
         {"id": "moment:b", "type": "moment", "nom": "Agriculture and Fisheries Council", "mots": ["Council of the EU"],
          "date": "2026-12-10", "famille": "Sommet, rencontre", "origine": "calendrier (Conseil de l'UE)"},
         {"id": "moment:c", "type": "moment", "nom": "loin", "mots": ["Fed"], "date": "2027-03-01", "famille": "Banque centrale"},
         {"id": "theme:x", "type": "theme", "nom": "Liban", "mots": ["Hezbollah"]}]
    A = {"pics": [{"id": "theme:x", "recents": 9, "avant": 1, "rapport": 2.1}]}
    monkeypatch.setattr(at, "dates_articles", lambda c, m, d: [])
    L = qp.construire(c, date(2026, 12, 6), S, A)
    noms = [x["nom"] for x in L["sujets"]]
    assert noms == ["Liban", "réunion de la BCE"]                      # pic d'abord ; Conseil ministériel et moment lointain écartés
    assert L["sujets"][1]["angle_mort"] and L["sujets"][0]["raisons"] == ["en hausse ×2.1"]
    assert "taux directeur" in L["sujets"][1]["tournures"][0]
    monkeypatch.setattr(qp, "DOSSIER", tmp_path)
    f = qp.ecrire(L)
    qp.ecrire({**L, "sujets": []})                                     # jamais réécrite
    assert len(json.loads(f.read_text())["sujets"]) == 2


def test_mesure_prospective():
    liste = lambda S: {"sujets": S}
    fed = {"type": "moment", "famille": "Banque centrale", "mots": ["Fed"]}
    gaza = {"type": "theme", "mots": ["Gaza"]}
    listes, jeux = {}, {}
    for k, j in enumerate(["2027-01-03", "2027-01-17", "2027-01-31", "2027-02-14"]):
        d = date.fromisoformat(j)
        listes[(d.fromordinal(d.toordinal() - 2)).isoformat()] = liste([fed, gaza])
        listes[(d.fromordinal(d.toordinal() - 29)).isoformat()] = liste([fed])
        jeux[j] = [{"source": "polymarket", "question": "Ceasefire in Gaza?"}, {"source": "kalshi", "question": "Fed cut?"},
                   {"source": "metaculus", "question": "Gaza?"}, {"source": "manifold", "question": "Rain?"}]
    r = qp.mesurer(listes, jeux, tirages=200)
    assert r["pret"] and r["questions"] == 12 and r["part_fraiche"] == round(8 / 12, 4) and r["part_temoin"] == round(6 / 12, 4)   # les fenêtres témoin des jeux 3 et 4 contiennent des listes fraîches des jeux 1 et 2
    assert not qp.mesurer(listes, dict(list(jeux.items())[:3]))["pret"]
