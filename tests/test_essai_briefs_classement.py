"""Essai briefs-classement : bras d'un brief et mesure (parts, δ, intervalle par nuits)."""
from mise_au_point import essai_briefs_classement as e


def test_bras_et_mesure():
    assert e.bras({"famille": "classement", "modele": "telephone/q"}) == "classement"
    assert e.bras({"famille": "monde", "modele": "mistral"}) == "tour_de_role"
    assert e.bras({"famille": "monde", "modele": "telephone/q"}) is None
    L = [(f"n{k}", "classement", 1) for k in range(10)] + [(f"n{k}", "tour_de_role", 0) for k in range(10)]
    m = e.mesure(L)
    assert m["part_classement"] == 1.0 and m["part_tour_de_role"] == 0.0 and m["gagne"] and m["ic95"][0] == 1.0
