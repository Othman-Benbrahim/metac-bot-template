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


# ---- branchement dans le bot (0.10.525, critère atteint pour le Grand Lac Salé le 2026-11-30, 2 h 05) ----
import csv as _csv
import re as _re
from functools import lru_cache as _lru
from pathlib import Path as _Path

BRANCHEES = {"grand_lac_sale_sud_ft", "grand_lac_sale_nord_ft"}           # critère atteint aux horizons 7, 30, 90
H_MAX = 95                                                              # au-delà du dernier horizon calibré : silence
LAC = _re.compile(r"\bgreat salt lake\b", _re.I)
NIVEAU = _re.compile(r"\b(water )?(level|elevation)\b|\bsurface elevation\b", _re.I)
NORD = _re.compile(r"\bnorth(ern)? arm\b|\bsaline\b|\bgunnison\b|\b10010100\b", _re.I)
# relecture du 2026-11-30 : un extremum ou une moyenne sur une période n'est pas la valeur à une date
AUTRE_GRANDEUR = _re.compile(r"\b(minimum|maximum|min|max|average|mean|peak|highest|lowest|record)\b", _re.I)
FICHIER = _Path("registre") / "series-publiques.csv"


@_lru(maxsize=1)
def _series_publiques() -> dict[str, list[tuple[date, float]]]:
    s: dict[str, list[tuple[date, float]]] = {}
    if not FICHIER.exists():
        return s
    for r in _csv.DictReader(FICHIER.open(encoding="utf-8")):
        if r.get("serie") in BRANCHEES:
            try:
                s.setdefault(r["serie"], []).append((date.fromisoformat(r["jour"]), float(r["valeur"])))
            except (KeyError, ValueError):
                continue
    return {k: sorted(v) for k, v in s.items()}


def serie_du_titre(titre: str) -> str | None:
    """Série nommée par une question numérique ; None si rien de calibré ne correspond."""
    if LAC.search(titre or "") and NIVEAU.search(titre or "") and not AUTRE_GRANDEUR.search(titre or ""):
        return "grand_lac_sale_nord_ft" if NORD.search(titre) else "grand_lac_sale_sud_ft"
    return None


def fourchette_serie(titre: str, jour: str, fin: str | None, bas=None, haut=None) -> dict | None:
    """Percentiles de la série à l'échéance, sur les seules observations antérieures à `jour`. None si la série n'est
    pas calibrée, si l'échéance dépasse H_MAX jours, ou si la dernière valeur sort de l'échelle de la question (unité
    différente, par exemple des mètres)."""
    serie = serie_du_titre(titre)
    if not serie or not fin:
        return None
    j, f = date.fromisoformat(jour), date.fromisoformat(fin)
    pts = [p for p in _series_publiques().get(serie, []) if p[0] < j]
    if not pts:
        return None
    d0, x0 = pts[-1]
    h = (f - d0).days
    if not 1 <= h <= H_MAX or (j - d0).days > 10:
        return None
    if bas is not None and haut is not None and not (float(bas) - 5 <= x0 <= float(haut) + 5):
        return None
    c = centiles(pts, d0, h, serie)
    if not c:
        return None
    return {"serie": serie, "derniere_valeur": x0, "date": d0.isoformat(), "horizon_jours": h, "percentiles": c}
