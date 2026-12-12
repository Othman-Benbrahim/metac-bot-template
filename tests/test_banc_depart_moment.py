"""Essai depart-moment : consignes de la version 2 et mesure."""
import banc_depart_moment as b
import banc_jugement_alphabet as bja

Q = {"titre": "Will the Fed raise X?", "cloture": "2026-12-11", "criteres": "c", "contexte": "x"}


def test_consignes_version_2():
    a = b.consigne_seul(bja.consigne_a(Q, 0.12, "rech", "2026-12-02"))
    assert "TAUX DE BASE" not in a and "0.120" not in a and "Pars du taux de base" not in a
    n = b.vers_depart(bja.consigne_notes(Q, 0.4, "rech", "2026-12-02"))
    assert "POINT DE DÉPART (avis du modèle seul" in n and "questions semblables" not in n and "0.400" in n


def test_resumer():
    ls = [{"p_v1": 0.2, "p_v2": 0.6, "p_seul": 0.5, "issue": 1}] * 30 + [{"p_v1": 0.9, "p_v2": 0.9, "issue": 0, "exclue": True}]
    r = b.resumer(ls)
    assert r["questions"] == 30 and r["exclues"] == 1 and r["delta"] < 0 and r["gagne"]
