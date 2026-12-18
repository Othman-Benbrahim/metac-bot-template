"""Indicateurs qui bougent lentement (inflation, chômage, sondages) : fourchette de la prochaine publication
(0.10.404, préenregistrement preenregistrements/indicateurs-lents.md). Dernière valeur publiée + quantiles empiriques des
variations passées entre deux publications (36 dernières). Rien dans le bot à ce stade.
"""
from __future__ import annotations


def fourchette_suivante(valeurs: list[float], h: int = 1, ps=(0.1, 0.2, 0.4, 0.6, 0.8, 0.9), fenetre: int = 36):
    """`valeurs` : publications successives, de la plus ancienne à la plus récente. h : nombre de publications à venir."""
    if len(valeurs) < fenetre // 2 + h + 1:
        return None
    v = valeurs[-(fenetre + h):]
    pas = sorted(b - a for a, b in zip(v[:-h], v[h:]))
    if not pas:
        return None
    def q(p):
        i = p * (len(pas) - 1)
        lo, hi = int(i), min(len(pas) - 1, int(i) + 1)
        return pas[lo] + (pas[hi] - pas[lo]) * (i - lo)
    return [(p, valeurs[-1] + q(p)) for p in ps]


# ---- branchement (0.10.404) : séries FRED déjà collectées, prochaine publication seulement (h = 1)
import csv as _csv
import re as _re
from pathlib import Path as _Path

_FRED = _Path("registre") / "fred.csv"
SERIES = [  # (motif du titre, série FRED, transformation)
    (_re.compile(r"\bcore\b.*\b(cpi|consumer price)\b.*\b(year[- ]over[- ]year|yoy|annual|12-month)\b|"
                 r"\b(year[- ]over[- ]year|yoy|annual|12-month)\b.*\bcore\b.*\b(cpi|consumer price)\b", _re.I), "CPILFESL", "glissement"),
    (_re.compile(r"\b(u\.?s\.?|united states|american)\b.*\b(cpi|consumer price)\b.*\b(year[- ]over[- ]year|yoy|annual|12-month)\b", _re.I), "CPIAUCSL", "glissement"),
    (_re.compile(r"\b(u\.?s\.?|united states|american)\b.*\bunemployment rate\b", _re.I), "UNRATE", "niveau"),
    (_re.compile(r"\b(university of michigan|umich)\b.*\bsentiment\b", _re.I), "UMCSENT", "niveau"),
]


_US = _re.compile(r"\b(u\.?s\.?|united states|american|bls)\b", _re.I)
# 2026-12-18 : les titres « University of Michigan » sans « US » ne passent pas ce filtre (UMCSENT ne s'est jamais
# déclenché) ; le réactiver est une décision de l'auteur (registre, « reste »).
# 2026-12-18 (titres pièges) : une sous-population, un autre indice ou une statistique sur l'année n'est pas la série
_PAS_LA_SERIE = _re.compile(r"\b(u-?[1245]|u-?6|cpi-w|wage earners|shelter|super[- ]?core|for (food|energy|gasoline|services|goods|rent)|"
                            r"california|texas|new york|florida|illinois|ohio|michigan unemployment|youth|teens?|teenage|black|white|hispanic|latino|asian|women|men|female|male|"
                            r"veterans?|college|graduates?|disabilit\w*|current conditions|expectations?|average|mean|"
                            r"highest|lowest|peak|maximum|minimum|change in)\b|(?<!united )\bstates?\b", _re.I)
_AILLEURS = _re.compile(r"\b(tokyo|japan\w*|euro\w*|uk|britain|british|china|chinese|canada|canadian|germany|german|"
                        r"france|french|india\w*|brazil\w*|mexic\w*|korea\w*|australia\w*|turkey|turkish|argentin\w*)\b", _re.I)


def serie_publication(titre: str) -> str | None:
    """Série FRED nommée par une question américaine sans autre pays, ou None."""
    if not _US.search(titre or "") or _AILLEURS.search(titre or "") or _PAS_LA_SERIE.search(titre or ""):
        return None
    for rx, serie, _tr in SERIES:
        if rx.search(titre or ""):
            return serie
    return None


_MOIS_PUB = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"], 1)}
_MOIS_PUB_RX = _re.compile(r"\b(" + "|".join(_MOIS_PUB) + r")\s+(20\d\d)\b", _re.I)


def mois_suivant_demande(titre: str, pts: list[tuple[str, float]]) -> bool:
    """2026-12-18 (titres pièges) : la brique ne sait que la PROCHAINE publication (h = 1). Si le titre nomme un mois,
    ce doit être le mois qui suit la dernière valeur connue ; sans mois nommé, on garde la prochaine publication."""
    ms = _MOIS_PUB_RX.findall(titre or "")
    if not ms:
        return True
    a, mo = int(pts[-1][0][:4]), int(pts[-1][0][5:7])
    return (a + mo // 12, mo % 12 + 1) in {(int(y), _MOIS_PUB[n.lower()]) for n, y in ms}


def fourchette_publication(titre: str) -> dict | None:
    """Fourchette de la prochaine publication d'une série FRED reconnue dans le titre (question numérique) ; seulement
    pour une question américaine sans mention d'un autre pays. 0.10.405 : inflation de Tokyo (e-Stat)."""
    t_ = fourchette_tokyo(titre)
    if t_ is not None:
        return t_
    serie = serie_publication(titre)
    if serie is None or not _FRED.exists():
        return None
    tr = next(t for _, s, t in SERIES if s == serie)
    pts = sorted((r["jour"], float(r["valeur"])) for r in _csv.DictReader(_FRED.open(encoding="utf-8")) if r["serie"] == serie)
    if not pts or not mois_suivant_demande(titre, pts):
        return None
    x = [v for _, v in pts]
    if tr == "glissement":
        x = [100 * (x[i] / x[i - 12] - 1) for i in range(12, len(x))]
    f = fourchette_suivante(x)
    if not f:
        return None
    return {"serie": serie, "transformation": tr, "derniere_valeur": round(x[-1], 3), "date": pts[-1][0], "percentiles": f}


# ---- branchement (0.10.405) : inflation de Tokyo hors produits frais, e-Stat (preenregistrements/inflation-tokyo.md,
# critère atteint : 0,751 / 0,610). This service uses API functions from e-Stat, however its contents are not
# guaranteed by government.
MENTION_ESTAT = "This service uses API functions from e-Stat, however its contents are not guaranteed by government."
_ESTAT = _Path("registre") / "estat-tokyo-cpi.csv"
# 2026-12-17 (corrections-score-2026-12-17.md, partie A1) : « Tokyo », « core » (ou « excluding fresh food ») et l'indice
# dans n'importe quel ordre (« Tokyo 23-ward CPI excluding fresh food ("core") » n'était pas reconnu). L'indice hors
# produits frais ET énergie (« core-core ») est une autre série : il reste écarté.
_TOKYO = _re.compile(r"^(?=.*\btokyo\b)(?=.*(\bcore\b|excluding fresh food))(?=.*\b(cpi|consumer price|inflation)\b)"
                     r"(?!.*((and|&|,)\s*energy\b|core\s*[-‐‑–—]?\s*core|\bnew core\b))", _re.I | _re.S)
_MOIS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
_MOIS_RX = _re.compile(r"\b(" + "|".join(_MOIS) + r")\s+(20\d\d)\b", _re.I)


def fourchette_tokyo(titre: str) -> dict | None:
    """Mois demandé = mois suivant la dernière valeur publiée (seul horizon calibré) ; sinon rien."""
    if not _TOKYO.search(titre or "") or not _ESTAT.exists():
        return None
    m = _MOIS_RX.search(titre or "")
    if not m:
        return None
    cible = f"{m.group(2)}-{_MOIS[m.group(1).lower()]:02d}"
    pts = sorted((r["mois"], float(r["inflation_hors_frais_sur_un_an"]))
                 for r in _csv.DictReader(_ESTAT.open(encoding="utf-8")) if r["base"] == "2025")
    if not pts:
        return None
    a, mo = map(int, pts[-1][0].split("-"))
    suivant = f"{a + mo // 12}-{mo % 12 + 1:02d}"
    if cible != suivant:
        return None
    f = fourchette_suivante([v for _, v in pts])
    if not f:
        return None
    return {"serie": "TOKYO_CORE_CPI", "transformation": "glissement publié", "derniere_valeur": pts[-1][1],
            "date": pts[-1][0], "percentiles": f, "mention": MENTION_ESTAT}


# ---- 0.10.407 (décision de l'auteur du 2026-11-20, 22 h 01) : le modèle naïf ne remplace le bot que si sa recherche
# ne contient pas de consensus des économistes (bien plus précis à un mois) ; sinon il reste en ombre.
_CONSENSUS = _re.compile(
    r"\bconsensus\b|\beconomists?\b[^.]{0,60}\b(expect|forecast|estimate|project|see|predict|polled|survey)|"
    r"\b(reuters|bloomberg|nikkei|quick|dow jones|wall street journal)\b[^.]{0,40}\b(poll|survey)\b|"
    r"\bmedian (forecast|estimate|expectation)\b|\b(forecasts?|estimates?) (of|for|at) [+-]?\d+(\.\d+)?\s?%", _re.I)


def consensus_trouve(recherche: str) -> bool:
    return bool(_CONSENSUS.search(recherche or ""))
