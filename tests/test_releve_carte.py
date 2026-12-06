import json
from datetime import datetime, timezone

import releve_carte as rc


def test_releve(tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "APPORTS", tmp_path / "a.jsonl")
    monkeypatch.setattr(rc, "RELEVES", tmp_path / "r.json")
    monkeypatch.setattr(rc, "DOSSIER", tmp_path)
    monkeypatch.setattr(rc, "REGISTRE", tmp_path / "registre")
    (tmp_path / "registre").mkdir()
    (tmp_path / "registre" / "hypotheses.json").write_text(json.dumps({"hypotheses": [{"id": "banque-centrale", "titre": "Inertie de la Fed", "statut": "validee_test"}]}))
    (tmp_path / "a.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [
        {"cible": "hyp:banque-centrale", "type": "commentaire", "texte": "à vérifier en 2027", "le": "2026-12-06T10:00:00Z"},
        {"cible": "noeud:ormuz:blocus", "cible_nom": "Blocus", "type": "chiffre", "valeur": 15, "texte": "fermé 7 jours",
         "echeance": "2026-12-07", "le": "2026-12-01T10:00:00Z"}]))
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    appel = lambda m, msgs, env: (json.dumps({"resume": "Un commentaire.", "tests_proposes": [{"sujet": "Fed", "test": "t", "donnees": "d", "critere": "c"}]}), 5, 5)  # noqa: E731
    out = rc.principal(datetime(2026, 12, 7, 17, 12, tzinfo=timezone.utc), appel)
    assert out["apports"] == 2 and out["echus"] == 1
    r = json.loads((tmp_path / "r.json").read_text())[0]
    md = r["markdown"]
    assert r["nom"] == "releve-carte-2026-12-07.md" and "Inertie de la Fed" in md and "Un commentaire." in md
    assert "Tests proposés" in md and "fermé 7 jours" in md
    out2 = rc.principal(datetime(2026, 12, 10, 17, 12, tzinfo=timezone.utc), appel)
    assert out2["apports"] == 0 and out2["appels_ia"] == 0                              # rien de neuf : pas d'appel
