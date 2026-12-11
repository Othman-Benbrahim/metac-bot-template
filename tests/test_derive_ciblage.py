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
