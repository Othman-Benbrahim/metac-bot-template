"""Fourchette du rendement du Trésor américain à 2, 10 ou 30 ans à une date (questions numériques).

Branchement décidé par l'auteur le 2026-12-17 à 21 h 41 après le banc préenregistré
(preenregistrements/fourchettes-familles.md, registre/fourchettes-familles.json) : famille des taux, critère atteint
(intervalle 80 % : 0,788 à 7 jours, 0,793 à 14 jours ; 60 % : 0,622 et 0,610). Même modèle que le banc, rien de réglé :
loi normale de la variation en points, volatilité sur les 30 dernières variations quotidiennes (FRED DGS2, DGS10, DGS30,
registre/fred.csv), annualisée sur 252 jours ; temps compté depuis le jour de la prévision (comme le banc, qui part
du jour de départ avec la dernière valeur connue avant). Calibré à 7 et 14 jours : la brique ne sert que jusqu'à 15 jours.
Relecture indépendante du 2026-12-17 : garde sur les bornes de la question (le dernier rendement doit être dans les bornes,
sinon la question porte sur une autre grandeur : points de base, variation) et exclusions étendues.

Reconnaissance volontairement étroite : rendement du Trésor américain (« Treasury », « UST »), échéance 2, 10 ou 30 ans,
et rien qui en fasse une autre grandeur (adjudication, bons, TIPS, écart, courbe, autre pays).
"""
from __future__ import annotations

import math
import re
from datetime import date

ECHEANCES = [("DGS2", re.compile(r"\b(2|two)[- ]?(year|yr|y)\b", re.I)),
             ("DGS10", re.compile(r"\b(10|ten)[- ]?(year|yr|y)\b", re.I)),
             ("DGS30", re.compile(r"\b(30|thirty)[- ]?(year|yr|y)\b", re.I))]
AMERICAIN = re.compile(r"\b(ust|treasury|treasuries)\b", re.I)
RENDEMENT = re.compile(r"\byields?\b", re.I)
AUTRE = re.compile(r"\b(auction|reopening|bills?|tips|inflation-protected|real yield|breakeven|spread|curve|"
                   r"inversion|italian|italy|japan\w*|german\w*|bunds?|gilts?|uk|british|french|france|china|chinese|"
                   r"jgbs?|btps?|oats?|mortgage|corporate|high[- ]yield|municipal|change in|difference|percent(age)? change|"
                   r"basis points?|bps?|rise|fall|increase|decrease|move|highest|lowest|high|low|average|mean|peak|max\w*|"
                   r"min\w*|australia\w*|canad\w*|india\w*|spain|spanish|euro\w*|swiss|brazil\w*|mexic\w*|general account)\b", re.I)
HORIZON_MAX = 15          # jours ; calibré à 7 et 14 jours
FRAICHEUR = 5             # jours : dernière valeur au plus 5 jours avant la date d'information
FENETRE, JOURS_AN = 30, 252


def serie_du_titre(titre: str) -> str | None:
    t = titre or ""
    if not (AMERICAIN.search(t) and RENDEMENT.search(t)) or AUTRE.search(t):
        return None
    s = [nom for nom, rx in ECHEANCES if rx.search(t)]
    return s[0] if len(s) == 1 else None


def fourchette(titre: str, jour: str, fin: str | None, bas=None, haut=None) -> dict | None:
    """Percentiles du rendement à l'échéance, ou None (pas un rendement reconnu, horizon hors calibrage, données
    anciennes ou absentes)."""
    import seuils_prix as sp
    serie = serie_du_titre(titre)
    if serie is None or not fin or fin <= jour:
        return None
    pts = [(j, v) for j, v in sp.series().get(serie, []) if j < jour]
    if len(pts) < FENETRE + 1:
        return None
    j0, s0 = pts[-1]
    if (date.fromisoformat(jour) - date.fromisoformat(j0)).days > FRAICHEUR:
        return None
    h = (date.fromisoformat(fin) - date.fromisoformat(jour)).days
    if not 0 < h <= HORIZON_MAX:
        return None
    try:
        if (bas is not None and s0 < float(bas)) or (haut is not None and s0 > float(haut)):
            return None                # la question ne porte pas sur le niveau du rendement en pour cent
    except (TypeError, ValueError):
        return None
    vals = [v for _, v in pts[-FENETRE - 1:]]
    d = [b - a for a, b in zip(vals[:-1], vals[1:])]
    m = sum(d) / len(d)
    sig = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1)) * math.sqrt(JOURS_AN)
    pc = [(p, s0 + sig * math.sqrt(h / 365) * sp.quantile_normal(p)) for p in (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)]
    return {"actif": f"taux {serie}", "dernier_prix": s0, "date_prix": j0, "sigma_annuel": round(sig, 4),
            "echeance": fin, "percentiles": pc,
            "commentaire": (f"\n\nTreasury-yield rule (coded): last FRED {serie} {s0:.2f}% on {j0}; volatility of the last 30 "
                            f"daily changes {sig:.2f} points a year; normal changes to {fin} (calibrated on 2018-2026: 80% range "
                            f"held 0.79 of outcomes).")}
