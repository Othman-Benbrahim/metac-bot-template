import json
from datetime import date

import recherche_index as ri
import recherche_fil as rf


def test_composer(tmp_path, monkeypatch):
    import recherche_question as rq
    monkeypatch.setattr(rq, "decouper", lambda q, registre=None, auj=None, _d=rq.decouper: _d(q, tmp_path / "x.jsonl", date(2026, 12, 5)))
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://e/{k}", "titre": f"Eisenkot coalition talks {k}", "date": "2026-12-04", "genre": "flux"}
                   for k in range(8)] + [{"lien": "https://d/1", "titre": "Drones over Kyiv", "date": "2026-12-04", "genre": "flux"}])
    reg = tmp_path / "qa.jsonl"
    reg.write_text(json.dumps({"titre": "Will Gadi Eisenkot be Prime Minister of Israel on December 31, 2026?"}) + "\n")
    sources = [{"id": "x.org", "flux": "https://x.org/feed", "questions_couvertes": 2, "parlants": 3, "domaine": "x.org"}]
    notes = lambda q: {"https://e/0": 1} if "eisenkot" in q.lower() else {}          # noqa: E731
    cartes = rf.composer(c, reg, sources, notes, termes=["drones"], graine=1)
    genres = [x["genre"] for x in cartes]
    assert "source" in genres and "question" in genres and "mot" in genres
    liens = [x["resultat"]["lien"] for x in cartes if x["genre"] == "question"]
    assert "https://e/0" not in liens                                   # déjà noté : écarté
    assert any(x.get("hesitation") for x in cartes)                     # au moins une carte d'hésitation
    vus = {x["id"] for x in cartes}
    assert not ({x["id"] for x in rf.composer(c, reg, sources, notes, termes=["drones"], vus=vus, graine=2)} & vus)
