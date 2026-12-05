"""2026-12-05 : étude de la baisse sur les prévisions du bot, données factices."""
import json

import etude_baisse_bot as e


def test_selection_jours_et_regle(tmp_path):
    (tmp_path / "jugement-questions.jsonl").write_text(json.dumps(
        {"source": "metaculus", "id": "1", "jeu": "2026-01-01", "horizon": 100, "resolue_le": "2026-04-11", "issue": 0}) + "\n")
    (tmp_path / "banc-jugement-alphabet.jsonl").write_text("\n".join(json.dumps(x) for x in [
        {"question_id": "metaculus:1:2026-01-01", "forme": "echeance", "issue": 0, "p_M": 0.4, "p_A": 0.3},
        {"question_id": "metaculus:1:2026-01-01", "forme": "echeance", "issue": 0, "p_M": 0.9},
        {"question_id": "metaculus:2:2026-01-01", "forme": "election", "issue": 1, "p_M": 0.5}]) + "\n")
    qs = e.questions(tmp_path)
    assert len(qs) == 1 and qs[0]["p_M"] == 0.4
    j = e.jours(qs[0], "p_M")
    assert j and all(D <= H for _, H, D in j) and min(f for f, _, _ in j) >= e.F_MIN
    assert e.ecart(qs, "p_M")["ecart"] < 0
