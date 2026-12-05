"""2026-12-05 : brique 1, acteurs qui trancheront les questions ouvertes (modèle simulé)."""
import json

import acteurs_questions as aq


def test_ouvertes_et_ecriture(tmp_path, monkeypatch):
    (tmp_path / "journal-bot.jsonl").write_text("\n".join(json.dumps(x) for x in [
        {"question_id": "1", "publie": True, "titre": "Will Palisades fuel loading finish before Dec 16?", "resolution_prevue": "2026-12-16"},
        {"question_id": "2", "publie": True, "titre": "Old", "resolution_prevue": "2026-11-01"},
        {"question_id": "3", "publie": False, "titre": "Not posted", "resolution_prevue": "2027-01-01"},
        {"question_id": "4", "publie": True, "titre": "Resolved", "resolution_prevue": "2027-01-01"}]) + "\n")
    (tmp_path / "issues.jsonl").write_text(json.dumps({"question_id": "4", "issue": 1}) + "\n")
    qs = aq.ouvertes(tmp_path, "2026-12-05")
    assert [q["question_id"] for q in qs] == ["1"]
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre").mkdir()
    for f in ("journal-bot.jsonl", "issues.jsonl"):
        (tmp_path / "registre" / f).write_text((tmp_path / f).read_text())
    monkeypatch.setattr(aq, "ouvertes", lambda: qs)

    def appel(m, msgs):
        assert "probability" in msgs[0]["content"].lower()
        return json.dumps({"faits": [], "acteurs": ["Holtec", "NRC"], "sources": ["nrc.gov"], "termes": ["Palisades fuel load"]})
    assert aq.principal(appel=appel, relais=[("faux/modele", None)]) == 0
    l = json.loads((tmp_path / "registre" / "questions-acteurs.jsonl").read_text().splitlines()[0])
    assert l["acteurs"] == ["Holtec", "NRC"] and l["question_id"] == "1"
    assert aq.principal(appel=appel, relais=[("faux/modele", None)]) == 0           # déjà notée : rien de plus
    assert len((tmp_path / "registre" / "questions-acteurs.jsonl").read_text().splitlines()) == 1
