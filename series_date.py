"""Brique « valeur d'une série publiée à une date » (préenregistrement preenregistrements/series-a-une-date.md).

Centiles de x(d₀ + h) = x₀ + Δ, où Δ sont les variations historiques sur h jours, toutes entièrement observées avant
d₀ (rien après), dans une fenêtre saisonnière de ± 30 jours pour les séries saisonnières. Aucun modèle de langue.
"""
from __future__ import annotations

from datetime import date, timedelta

PS = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)
MIN_VARIATIONS = 30
FENETRE_SAISON = 30

# série → (saisonnière, tolérance en jours pour lire une valeur à une date, bornes)
SERIES = {
    "grand_lac_sale_sud_ft": (True, 3, None),
    "grand_lac_sale_nord_ft": (True, 3, None),
    "suisse_regions_tres_sec_plus": (True, 7, (0.0, 38.0)),
    "suisse_regions_sec_plus": (True, 7, (0.0, 38.0)),
    "MORTGAGE30US": (False, 7, None),
}


def valeur_au(points: list[tuple[date, float]], jour: date, tol: int) -> float | None:
    """Dernière observation au plus tard `jour`, si elle date de moins de `tol` jours (points triés)."""
    import bisect
    i = bisect.bisect_right(points, (jour, float("inf"))) - 1
    if i < 0 or (jour - points[i][0]).days > tol:
        return None
    return points[i][1]


def _ecart_saison(a: date, b: date) -> int:
    d = abs(a.timetuple().tm_yday - b.timetuple().tm_yday)
    return min(d, 365 - d)


def quantile(xs: list[float], p: float) -> float:
    s = sorted(xs)
    k = p * (len(s) - 1)
    i = int(k)
    return s[i] if i + 1 >= len(s) else s[i] + (k - i) * (s[i + 1] - s[i])


def variations(points: list[tuple[date, float]], d0: date, h: int, saison: bool, tol: int) -> list[float]:
    debut_taux = d0 - timedelta(days=3653)
    out = []
    for d, x in points:
        if d + timedelta(days=h) > d0:                 # la variation doit être entièrement observée avant d₀
            break
        if saison and _ecart_saison(d, d0) > FENETRE_SAISON:
            continue
        if not saison and d < debut_taux:
            continue
        y = valeur_au(points, d + timedelta(days=h), tol)
        if y is not None:
            out.append(y - x)
    return out


def centiles(points: list[tuple[date, float]], d0: date, h: int, serie: str) -> list[tuple[float, float]] | None:
    saison, tol, bornes = SERIES[serie]
    x0 = valeur_au(points, d0, tol)
    if x0 is None:
        return None
    dv = variations(points, d0, h, saison, tol)
    if len(dv) < MIN_VARIATIONS:
        return None
    out = []
    for p in PS:
        v = x0 + quantile(dv, p)
        if bornes:
            v = min(bornes[1], max(bornes[0], v))
        out.append((p, v))
    return out
