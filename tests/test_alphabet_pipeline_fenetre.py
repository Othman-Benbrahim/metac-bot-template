"""« during <mois> » : la fenêtre d'une question sur un mois à venir commence le 1er du mois (2026-12-18)."""
from datetime import date

import alphabet_pipeline as ap


def test_fenetre_mois_a_venir():
    t = "Will Russian Foreign Minister Sergey Lavrov visit Florida in December 2026?"
    assert ap.debut_fenetre(t) == date(2026, 12, 1)
    assert ap.jours_fenetre(t, date(2027, 1, 1), date(2026, 11, 24)) == 31          # et non 38
    assert ap.jours_fenetre(t, date(2027, 1, 1), date(2026, 12, 15)) == 17          # mois commencé : depuis aujourd'hui
    assert ap.jours_fenetre("Will X happen before 2027?", date(2027, 1, 1), date(2026, 11, 24)) == 38


def test_faux_positifs():
    a = date(2026, 11, 24)
    assert ap.jours_fenetre("Will X still be in office in March 2027?", date(2027, 3, 31), a) == 127
    assert ap.jours_fenetre("Will X happen in May 2027 or earlier?", date(2027, 5, 31), a) == 188
    assert ap.jours_fenetre("Will X announce before Nov 30 talks to be held in December 2026?", date(2026, 11, 30), a) == 6
    assert ap.jours_fenetre("Will Y, born in March 2020, run?", date(2027, 1, 1), a) == 38
    assert ap.jours_fenetre("Will X happen during January 2027?", date(2027, 2, 1), a) == 31
