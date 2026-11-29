"""Seuils de prix (0.10.398) : formules log-normales."""
import seuils_prix as sp


def test_a_la_date_symetrique():
    assert abs(sp.p_a_la_date(100, 100, 0.5, 0.1) - 0.5) < 1e-9
    assert sp.p_a_la_date(100, 120, 0.5, 0.1) < 0.5 < sp.p_a_la_date(100, 80, 0.5, 0.1)


def test_toucher_vaut_environ_deux_fois():
    p_date = sp.p_a_la_date(100, 130, 0.6, 0.05)
    p_touche = sp.p_atteint_avant(100, 130, 0.6, 0.05)
    assert abs(p_touche - 2 * p_date) < 1e-9


def test_actif():
    assert sp.actif("Will Bitcoin reach $110,000 by December 31, 2025?") == "CBBTCUSD"
    assert sp.actif("Will the S&P 500 close above 6000?") == "SP500"


def test_lire():
    q = sp.lire("Will Bitcoin reach $110,000 by December 31, 2025?")
    assert q == {"actif": "CBBTCUSD", "k": 110000.0, "type": "touche", "au_dessus": True}
    assert sp.lire("Will NVIDIA’s (NASDAQ Ticker: $NVDA) stock price close above $480 per share?")["actif"] == "NVDA"  # pas l'indice
    assert sp.estimer("Will Strategy (MSTR) close below $100 on Friday, November 27, 2026?", "2026-11-20", "2026-11-27") is None  # actions pas encore dans le bot
    assert sp.lire("Will Brent crude oil close above $100 on 27 November 2026?")["type"] == "date"


def test_estimer_et_fraicheur(monkeypatch):
    import math
    pts = [(f"2026-10-{d:02d}", 100 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 32)] + \
          [(f"2026-11-{d:02d}", 100 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 18)]
    monkeypatch.setattr(sp, "series", lambda: {"CBBTCUSD": pts})
    e = sp.estimer("Will Bitcoin close above $150 on December 31, 2026?", "2026-11-18", "2026-12-31")
    assert e and e["type"] == "date" and e["p"] < 0.05
    assert sp.estimer("Will Bitcoin close above $150 on December 31, 2026?", "2026-12-01", "2026-12-31") is None  # prix trop ancien


def test_echeance():
    assert sp.echeance("Will Bitcoin reach $110,000 by December 31, 2025?", "2025-03-02") == "2025-12-31"
    assert sp.echeance("Will bitcoin trade below $20,000 before 2023?", "2022-05-24") == "2022-12-31"


def test_quantiles_et_fourchette(monkeypatch):
    import math
    assert abs(sp.quantile_normal(0.9) - 1.2816) < 1e-3 and abs(sp.quantile_normal(0.1) + 1.2816) < 1e-3
    q = dict(sp.quantiles(100, 0.5, 14 / 365))
    assert q[0.1] < 100 < q[0.9] and abs(math.log(q[0.9] / 100) + math.log(q[0.1] / 100)) < 1e-9
    pts = [(f"2026-10-{d:02d}", 20000 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 32)] + \
          [(f"2026-11-{d:02d}", 20000 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 18)]
    monkeypatch.setattr(sp, "series", lambda: {"NASDAQCOM": pts})
    f = sp.fourchette("What will the Nasdaq Composite (^IXIC) close at on Friday, November 27, 2026?", "2026-11-18", "2026-11-27")
    assert f and len(f["percentiles"]) == 6
    assert sp.fourchette("What will Nvidia's (NVDA) closing share price be on Friday, November 27, 2026?", "2026-11-18", "2026-11-27") is None


def test_wti_avenant(monkeypatch):
    """0.10.523 : WTI et « Crude Oil (CL) » reconnus ; Brent + WTI dans le même titre reste ambigu ; fourchettes inchangées."""
    import math
    assert sp.actif("Will WTI Crude Oil (WTI) hit (HIGH) $110 in April?") == "DCOILWTICO"
    assert sp.actif("Will Crude Oil (CL) hit (LOW) $80 by end of June?") == "DCOILWTICO"
    assert sp.actif("Will Brent or WTI close above $90?") is None
    assert sp.actif("Will Brent crude oil close above $100?") == "DCOILBRENTEU"
    assert "DCOILWTICO" not in sp.FAMILLE_FOURCHETTES
    pts = [(f"2026-10-{d:02d}", 60 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 32)] + \
          [(f"2026-11-{d:02d}", 60 * math.exp(0.01 * ((-1) ** d))) for d in range(1, 18)]
    monkeypatch.setattr(sp, "series", lambda: {"DCOILWTICO": pts})
    t = "Will WTI crude oil hit $90 by December 31, 2026?"
    monkeypatch.setattr(sp, "PETROLE_WTI_DANS_LE_BOT", True)
    assert sp.estimer(t, "2026-11-18", "2026-12-31")["actif"] == "DCOILWTICO"
    monkeypatch.setattr(sp, "PETROLE_WTI_DANS_LE_BOT", False)
    assert sp.estimer(t, "2026-11-18", "2026-12-31") is None


def test_lectures_connues_avenant_wti():
    """Défauts mineurs consignés (relecture du 2026-11-29) : comportement actuel figé, toute correction passera par un
    préenregistrement."""
    low = sp.lire("Will Crude Oil (CL) hit (LOW) $80 by end of June?")
    assert low["type"] == "touche" and low["au_dessus"] is True      # « low » non lu ; sans effet : toucher est symétrique
    assert sp.p_atteint_avant(90, 80, 0.4, 0.1) == sp.p_atteint_avant(90, 80 * 1.0, 0.4, 0.1)
    assert sp.lire("Will WTI crude oil price close above $90/bbl before the end of 2023?")["type"] == "date"


def test_sens_texte_du_commentaire():
    """« hit (LOW) $80 » depuis 90 $ s'écrit « below » ; « à la date » garde la lecture du titre."""
    e = {**sp.lire("Will Crude Oil (CL) hit (LOW) $80 by end of June?"), "dernier_prix": 90.0}
    assert e["au_dessus"] is True and sp.sens_texte(e) == "below"
    assert sp.sens_texte({**e, "dernier_prix": 70.0}) == "above"
    d = {**sp.lire("Will Brent crude oil close below $60 on 27 November 2026?"), "dernier_prix": 50.0}
    assert d["type"] == "date" and sp.sens_texte(d) == "below"
