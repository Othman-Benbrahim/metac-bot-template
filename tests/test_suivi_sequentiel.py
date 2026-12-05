"""2026-12-05 : suivi valide à tout moment (anywatch copié dans tiers/)."""
import json

import suivi_sequentiel as ss


def _ecrire(tmp_path, journal, issues):
    (tmp_path / "journal-bot.jsonl").write_text("\n".join(json.dumps(x) for x in journal) + "\n", encoding="utf-8")
    (tmp_path / "issues.jsonl").write_text("\n".join(json.dumps(x) for x in issues) + "\n", encoding="utf-8")


def test_questions_derniere_publication_et_ordre(tmp_path):
    _ecrire(tmp_path, [
        {"question_id": "1", "publie": True, "p_poste": "0.3", "bras": {"A": {"p": 0.3}}, "bras_M": {"statut": "erreur"}},
        {"question_id": "1", "publie": True, "p_poste": "0.8", "bras": {"A": {"p": 0.7}}, "bras_M": {"p": 0.8}},
        {"question_id": "2", "publie": False, "p_poste": "0.5"},
        {"question_id": "3", "publie": "True", "p_poste": "0.1", "bras": {"A": {"p": 0.2}}, "bras_M": {"p": 0.1, "statut": "erreur"}}],
        [{"question_id": "3", "issue": 0, "constatee_le": "2026-12-01"}, {"question_id": "1", "issue": 1, "constatee_le": "2026-12-02"},
         {"question_id": "2", "issue": 1, "constatee_le": "2026-12-03"}])
    qs = ss.questions(tmp_path)
    assert [q["question_id"] for q in qs] == ["3", "1"]
    assert qs[1]["p"] == 0.8 and qs[1]["p_M"] == 0.8 and qs[0]["p_M"] is None


def test_m_nettement_meilleur_finit_par_trancher():
    qs = [{"question_id": str(i), "issue": i % 2, "p": 0.9 if i % 2 else 0.1, "p_A": 0.5,
           "p_M": 0.9 if i % 2 else 0.1, "constatee_le": ""} for i in range(60)]
    r = ss.suivre(qs)
    assert r["M_contre_A"]["verdict"] == "M meilleur que A"
    assert r["brier_contre_50"]["verdict"] == "meilleur que répondre 50 %"
    lo, hi = r["taux_reussite"]["intervalle_95_tout_moment"]
    assert lo > 0.8


def test_peu_de_questions_pas_tranche():
    qs = [{"question_id": "1", "issue": 1, "p": 0.08, "p_A": 0.2, "p_M": 0.08, "constatee_le": ""}]
    assert ss.suivre(qs)["M_contre_A"]["verdict"] == "pas encore tranché"
