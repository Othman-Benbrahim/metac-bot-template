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


def test_fiche_sans_reseau(tmp_path):
    import recherche_index as ri
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://n/1", "titre": "Gold prices slip as dollar firms", "date": "2026-12-04", "source": "X",
                    "genre": "flux"},
                   {"lien": "https://n/3", "titre": "Alpenglow bathes Himalayas in gold", "date": "2026-12-04", "source": "Z",
                    "genre": "flux"},
                   {"lien": "https://n/2", "titre": "Silver demand", "date": "2026-12-03", "source": "Y", "genre": "flux"}])
    f = bm.fiche("Will Gold (GC) hit (HIGH) $5,000 by end of January?", date(2026, 12, 5),
                 valeur={"valeur": 4000.0, "date": "2026-12-04", "source": "test"}, index=c)
    assert f["actif"] == "or" and f["ecart_pct"] == 25.0 and f["jours_restants"] == 57
    assert [r["date"] for r in f["rendez_vous"]] == ["2026-12-09", "2026-12-10", "2027-01-13", "2027-01-27"]
    assert [a["lien"] for a in f["articles"]] == ["https://n/1"]
    t = bm.texte(f)
    assert "+25.0%" in t and "FOMC" in t and "5,000" in t and "4,000" in t and "probab" not in t.lower()
    p = bm.fiche("Will WTI Crude Oil (WTI) hit (HIGH) $90 in December?", date(2026, 12, 5), valeur={})
    assert any("4 weekly releases" in r["date"] for r in p["rendez_vous"])           # mercredis 9, 16, 23, 30 déc.
    assert bm.fiche("Israel participates in Eurovision 2026?", date(2026, 12, 5)) is None


def test_seuil_deja_atteint_et_actions():
    f = bm.fiche("Will Silver (SI) hit (LOW) $50 by end of January?", date(2026, 12, 5),
                 valeur={"valeur": 46.12, "date": "2026-12-04", "source": "test"})
    assert "ALREADY meets" in bm.texte(f)
    g = bm.fiche("Will Bitcoin reach $120,000 by December 31, 2026?", date(2026, 12, 5),
                 valeur={"valeur": 43878.0, "date": "2026-12-04", "source": "test"})
    assert "ALREADY" not in bm.texte(g)
    n = bm.fiche("Will NVIDIA (NVDA) close above $200 on December 31, 2026?", date(2026, 12, 5), valeur={})
    assert [r["date"] for r in n["rendez_vous"]] == ["2026-12-09", "2026-12-10"]
