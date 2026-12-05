"""2026-12-05 : étude GJP du temps qui passe, sur données factices (aucune donnée réelle)."""
import pytest

pd = pytest.importorskip("pandas")         # pandas n'est pas une dépendance du bot

import etude_gjp_temps as e


def _donnees():
    q = pd.DataFrame([{"ifp_id": "1001-0", "question_type": 0, "n_options": 2, "resolved": True, "q_status": "closed",
                       "q_text": "Will X happen before 1 June 2012?", "option_labels": ["a", "b"], "options": "(a) Yes (b) No", "outcome": "b",
                       "date_to_close": "06/01/12", "open_time": pd.Timestamp("2012-01-01"),
                       "cutoff_start_day": pd.Timestamp("2012-06-01")},
                      {"ifp_id": "1002-0", "question_type": 0, "n_options": 2, "resolved": True, "q_status": "closed",
                       "q_text": "Who will win the election?", "option_labels": ["a", "b"], "options": "(a) Candidate A (b) Candidate B", "outcome": "a",
                       "date_to_close": "06/01/12", "open_time": pd.Timestamp("2012-01-01"),
                       "cutoff_start_day": pd.Timestamp("2012-06-01")}])
    jours = pd.date_range("2012-01-02", "2012-05-31", freq="D")
    cd = pd.DataFrame({"ifp_id": "1001-0", "forecaster_group": "all", "day": jours, "n_standing": 50,
                       "crowd_mean": [[0.4 * (1 - i / len(jours)), 1 - 0.4 * (1 - i / len(jours))] for i in range(len(jours))]})
    return q, cd


def test_selection_et_regle():
    q, cd = _donnees()
    qs = e.questions_retenues(q)
    assert list(qs.ifp_id) == ["1001-0"] and int(qs.issue.iloc[0]) == 0
    j = e.jours_par_question(cd, qs, "all")
    g = j["1001-0"]
    assert (g.D <= g.H + 1e-12).all() and g.f.between(e.F_MIN, e.F_MAX).all()
    r = e.ecart(j, "D", "H")
    assert r["n_questions"] == 1 and r["ecart"] < 0
