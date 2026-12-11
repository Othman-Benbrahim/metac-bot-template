"""Dérive des fonds à volatilité cible (NASDAQ seulement), essai marches-familles (2026-12-11)."""
import math
from datetime import date, timedelta

import seuils_prix as spx


def _pts(vols):
    d, v, out = date(2026, 6, 1), 15000.0, []
    for i, s in enumerate(vols):
        v *= math.exp(s * (1 if i % 2 else -1))
        out.append((d.isoformat(), v))
        d += timedelta(days=1)
    return out


def test_derive_signe_et_perimetre(monkeypatch):
    calme_puis_agite = _pts([0.005] * 61 + [0.04])            # la volatilité monte → l'exposition baisse → flux < 0
    monkeypatch.setattr(spx, "points", lambda s: calme_puis_agite)
    jour = (date.fromisoformat(calme_puis_agite[-1][0]) + timedelta(days=1)).isoformat()
    m = spx.derive_ciblage("NASDAQCOM", jour)
    assert m < 0 and abs(m) < 1e-3
    assert spx.derive_ciblage("SP500", jour) == 0.0 and spx.derive_ciblage("CBBTCUSD", jour) == 0.0
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", False)
    assert spx.derive_ciblage("NASDAQCOM", jour) == 0.0


def test_derive_nulle_si_cours_anciens_ou_courts(monkeypatch):
    monkeypatch.setattr(spx, "points", lambda s: _pts([0.01] * 30))
    assert spx.derive_ciblage("NASDAQCOM", "2026-08-01") == 0.0
    monkeypatch.setattr(spx, "points", lambda s: _pts([0.01] * 80))
    assert spx.derive_ciblage("NASDAQCOM", "2027-06-01") == 0.0     # dernier cours trop ancien


def test_integration_estimer(monkeypatch):
    """La dérive déplace le seuil pour le NASDAQ seulement, jusqu'à 90 jours ; les autres actifs ne bougent pas."""
    P = _pts([0.005] * 61 + [0.04] + [0.01] * 3)
    jour = (date.fromisoformat(P[-1][0]) + timedelta(days=1)).isoformat()
    monkeypatch.setattr(spx, "points", lambda s: P)
    monkeypatch.setattr(spx, "etat", lambda s, j, n: (P[-1][1], 0.2))
    monkeypatch.setattr(spx, "vol_seance", lambda s, j, n=30: None)
    L = {"actif": "NASDAQCOM", "k": P[-1][1] * 1.05, "type": "date", "au_dessus": True, "juge": "cloture",
         "echeance": (date.fromisoformat(jour) + timedelta(days=30)).isoformat(), "lu_par": "modele"}
    m = spx.derive_ciblage("NASDAQCOM", jour)
    avec = spx.estimer("x", jour, "x", L)
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", False)
    sans = spx.estimer("x", jour, "x", L)
    assert m != 0 and avec["p"] != sans["p"] and "négligeable" in avec["loi"]
    long = dict(L, echeance=(date.fromisoformat(jour) + timedelta(days=200)).isoformat())
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", True)
    a, b = spx.estimer("x", jour, "x", long), None
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", False)
    b = spx.estimer("x", jour, "x", long)
    assert a["p"] == b["p"]                                   # au-delà de 90 jours : pas de dérive
    autre = dict(L, actif="SP500")
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", True)
    x1 = spx.estimer("x", jour, "x", autre)["p"]
    monkeypatch.setattr(spx, "DERIVE_CIBLAGE_NASDAQ", False)
    assert spx.estimer("x", jour, "x", autre)["p"] == x1
