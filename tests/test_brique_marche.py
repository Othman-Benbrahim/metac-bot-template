from datetime import date

import brique_marche as bm

J = date(2026, 1, 15)


def d(t):
    r = bm.detecter(t, J)
    return r and (r["actif"], r["sens"], r["seuil"], r["seuil_haut"], r["echeance"])


def test_formes_reconnues():
    assert d("Will Bitcoin reach $110,000 by December 31, 2025?") == ("CBBTCUSD", "au_dessus", 110000, None, "2025-12-31")
    assert d("Will Bitcoin dip to $105K in August?") == ("CBBTCUSD", "au_dessous", 105000, None, "2026-08-31")
    assert d("Bitcoin $64K in April?") == ("CBBTCUSD", "au_dessus", 64000, None, "2026-04-30")
    assert d("Will Gold (GC) hit (LOW) $4,200 by end of June?") == ("or", "au_dessous", 4200, None, "2026-06-30")
    assert d("Will NVIDIA (NVDA) close at $210–215 in 2025?") == ("NVDA", "intervalle", 210, 215, "2025-12-31")
    assert d("Will the 10-year Treasury par yield be at or above 5.00% on December 11, 2026?") == \
        ("taux_10_ans", "au_dessus", 5.0, None, "2026-12-11")
    assert d("Will the 10-year Treasury yield dip below 4% in 2025?") == ("taux_10_ans", "au_dessous", 4, None, "2025-12-31")
    assert d("Will Bitcoin dip below $100k before 2026?") == ("CBBTCUSD", "au_dessous", 100000, None, "2025-12-31")
    assert d("Will gas prices in the US reach a new all-time high before April 1, 2026?")[:2] == ("essence", "record")
    assert d("¿Cerrará la acción de Nvidia el 2025 más alta de lo que empezó?")[:2] == ("NVDA", "fin_vs_debut")
    assert d("Will US average gas price reach $4.690 in May 2026?") == ("essence", "au_dessus", 4.69, None, "2026-05-31")
    assert d("Will 1 Euro be worth less than 1 US Dollar before 2026?")[:3] == ("euro_dollar", "au_dessous", 1)


def test_pas_des_seuils_de_prix():
    for t in ["Will the S&P 500 AGAIN decrease by over 5% in one day in 2025?",   # variation sur une séance
              "Will MicroStrategy hold 600k+ BTC before July?",                    # détention, pas un prix
              "Will Trump sell 10k-25k Gold Cards in 2025?",
              "Will an AI get gold on any International Math Olympiad by the end of 2025?",
              "Will Bitcoin Dominance hit 70% before 2026?",
              "Will China unban Bitcoin in 2025?",
              "Israel participates in Eurovision 2026?"]:
        assert bm.detecter(t, J) is None, t
