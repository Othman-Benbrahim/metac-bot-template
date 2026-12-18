"""Contradicteur des briques (amendement du 2026-11-26, preenregistrements/dossier-interne.md, sections B, C et E bis).

Il confronte une brique à la question : la question est-elle dans le domaine de la brique, et la mesure tient-elle
devant le terrain ? Réponse fermée ; il ne donne pas de probabilité. Le code vérifie la citation (hors domaine) et la
présence de sources datées (contre le terrain). Pour l'instant : banc hors ligne (hors domaine) et ombre dans le bot.
"""
from __future__ import annotations

import json
import re

VERDICTS = ("conforme", "hors_domaine", "contre_terrain")


# 2026-12-18 (décision de l'auteur, 16 h 54) : le contradicteur relit aussi les briques numériques et à choix multiples,
# avec la même règle (« hors domaine », citation vérifiée par le code → la brique est écartée ; « contre le terrain » :
# en ombre). Domaines écrits ici, une ligne par famille.
DOMAINES_FOURCHETTES = {
    "prix_cloture": "the closing, settlement or end-of-day price (or level), or the price at a stated time, of ONE named "
                    "asset, index, commodity or cryptocurrency on ONE given date; NOT intraday highs or lows, averages "
                    "over a period, changes in percent, another asset, or a ratio",
    "taux": "the daily US Treasury yield for the 2, 10 or 30-year maturity on one given date (Treasury par yield curve "
            "rates, the same as FRED DGS2/DGS10/DGS30); NOT bills, TIPS, spreads, auction results, averages, or "
            "another country's bonds",
    "indicateur": "the next official release of one named economic indicator (as published in the official series); "
                  "NOT a revised figure, a different measure (core vs headline, month vs year), or a later release",
    "serie_date": "the value of one named published data series on one given date",
    "rougeole": "the cumulative count of measles cases reported by the US CDC for the current year at a given date",
    "revenu": "a company's total quarterly revenue (GAAP, as reported) for one quarter; NOT segment revenue, annual "
              "revenue, guidance, growth rates, or another company",
    "bpa": "a company's quarterly GAAP diluted earnings per share for the quarter the company gave guidance for; NOT "
           "adjusted or non-GAAP EPS, annual EPS, EPS growth, or beats versus consensus",
    "comptage": "a count of the same recurring event per period (per meeting, edition, day, week or month), for the "
                "next period or the one after; NOT a cumulative total, a count over several periods, a count already "
                "in progress, or an election result",
}


def mesure_texte(percentiles: list[tuple[float, float]] | None = None, options: dict | None = None) -> str:
    """Résumé lisible de la mesure d'une brique numérique (centiles) ou à choix multiples (probabilités)."""
    if options:
        return ", ".join(f"{k}: {v:.2f}" for k, v in options.items())
    return ", ".join(f"P{int(round(p * 100))} {x:,.3f}" for p, x in (percentiles or []))


def consigne(titre: str, criteres: str, famille: str, domaine: str, p_mesure: float | str, recherche: str = "") -> str:
    rech = recherche.strip() or "(none: judge the scope from the text only; do not use \"contre_terrain\")"
    return f"""You are the CONTRADICTOR of a forecasting bot. A coded rule (a "brick") produced a MEASURE for the
question below. Your only job is to check that the brick applies, and that its measure is not contradicted by facts.

QUESTION: {titre}
RESOLUTION CRITERIA: {criteres or "(not given)"}
BRICK FAMILY: {famille}
BRICK SCOPE (what it counts, and what it does not): {domaine}
MEASURE: {p_mesure if isinstance(p_mesure, str) else f"{p_mesure:.3f}"}
RESEARCH: {rech}

Verdicts:
- "conforme": the question is what the brick counts, and nothing in the research contradicts the measure.
- "hors_domaine": the question asks something the brick does not count (an extra option joined by "or", a condition,
  a whole period instead of one event, a collective body instead of a person, a count of targets...). Quote the exact
  words of the question or criteria that put it outside the scope.
- "contre_terrain": the question is in scope, but dated facts in the research show the measure is far from reality.
  List the sources (url and date).

Answer with ONE JSON object and nothing else:
{{"verdict": "conforme"}}
or {{"verdict": "hors_domaine", "citation": "exact words"}}
or {{"verdict": "contre_terrain", "sources": [{{"url": "...", "date": "YYYY-MM-DD"}}]}}"""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def analyser(rep: str, titre: str, criteres: str = "") -> dict:
    """Verdict admis par le code ; « illisible » ou « rejete » sinon."""
    m = re.search(r"\{.*\}", rep or "", re.S)
    try:
        x = json.loads(m.group(0)) if m else None
    except ValueError:
        x = None
    if not isinstance(x, dict) or x.get("verdict") not in VERDICTS:
        return {"verdict": "illisible"}
    v = x["verdict"]
    if v == "hors_domaine":
        brut = x.get("citation") if isinstance(x.get("citation"), str) else ""
        c = _norm(brut)
        # 2026-12-18 (décision de l'auteur, 17 h 52) : au moins deux mots, sauf un sigle écrit tel quel dans la
        # question ou les critères (G7, EPS, NFL…) ; un mot seul (« the », « annual ») ne suffit plus
        sigle = re.fullmatch(r"[A-Z0-9&.\-]{2,6}", brut.strip()) and re.search(
            r"(?<![\w])" + re.escape(brut.strip()) + r"(?![\w])", titre + " " + (criteres or ""))
        if (len(c) < 3 and not sigle) or c not in _norm(titre + " " + (criteres or "")):
            return {"verdict": "rejete", "motif": "citation_introuvable", "brut": x}
        if len(c.split()) < 2 and not sigle:
            return {"verdict": "rejete", "motif": "citation_trop_courte", "brut": x}
        return {"verdict": v, "citation": x["citation"]}
    if v == "contre_terrain":
        S = [s for s in (x.get("sources") or []) if isinstance(s, dict) and s.get("url") and s.get("date")]
        if not S:
            return {"verdict": "rejete", "motif": "sources_absentes", "brut": x}
        return {"verdict": v, "sources": S}
    return {"verdict": v}
