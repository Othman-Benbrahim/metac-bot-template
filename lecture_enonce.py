"""Lecture d'une question de seuil de prix PAR LE MODÈLE (décision de l'auteur, 2026-12-11, 6 h 39 : « la lecture de ce
type d'énoncé doit partir impérativement par le modèle, c'est dit »).

Avant, la brique des seuils de prix (seuils_prix.lire) décidait de la forme de la question avec des mots-clés du titre
(« reach », « close »…), et son chiffre était posté. Désormais, dans le bot :
  1. le motif d'actif de seuils_prix ne sert plus qu'à REPÉRER une question candidate (pour ne pas appeler le modèle
     sur toutes les questions) ;
  2. le modèle lit la question entière (titre, critères de résolution, petits caractères) et rend une fiche fermée ;
  3. le code vérifie la fiche (actif identique au repérage, seuil présent dans le texte, échéance plausible, champs
     complets). Fiche incomplète, incohérente ou « non reconnue » → pas de brique : la prévision du bot part.
Les mots-clés de forme (TOUCHE, A_DATE, JUGE_A_LA_CLOTURE) ne décident plus rien dans le bot ; ils restent pour les bancs
hors ligne (questions historiques, sans appel au modèle).
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

import seuils_prix as spx

NOMS = {
    "CBBTCUSD": "Bitcoin (BTC) in US dollars", "CBETHUSD": "Ethereum / Ether (ETH) in US dollars",
    "DCOILBRENTEU": "Brent crude oil", "DCOILWTICO": "WTI crude oil (including NYMEX Crude Oil CL futures)",
    "NASDAQCOM": "Nasdaq Composite index", "SP500": "S&P 500 index", "DJIA": "Dow Jones Industrial Average",
}
FORMES = {"a_la_date", "atteint_avant"}
JUGES = {"cloture", "seance"}
SENS = {"au_dessus", "en_dessous"}
TOLERANCE_SEUIL = 0.005          # le seuil rendu doit être un montant écrit dans le texte, à 0,5 % près
MARGE_ECHEANCE_JOURS = 7         # échéance lue au plus 7 jours après la date de résolution prévue de la question


def nom(code: str) -> str:
    return NOMS.get(code, f"{code} stock (share price)")


def candidat(titre: str) -> str | None:
    """Repérage seulement : l'actif suivi dont le titre parle (motif unique), ou None. Ne décide d'aucune forme."""
    return spx.actif(titre)


def consigne(titre: str, criteres: str, petits: str, jour: str, code: str) -> str:
    return f"""You read a forecasting question and fill a fixed form. You do NOT forecast. Today is {jour}.

QUESTION TITLE:
{titre}

RESOLUTION CRITERIA:
{(criteres or '').strip()[:4000]}

FINE PRINT:
{(petits or '').strip()[:3000]}

Answer only with one JSON object, no other text:
{{"reconnue": true or false,
  "actif": "{code}" or "autre",
  "seuil": number in the asset's own unit (e.g. 100000 for "$100k"),
  "forme": "a_la_date" or "atteint_avant" or "reste",
  "juge": "cloture" or "seance",
  "sens": "au_dessus" or "en_dessous",
  "echeance": "YYYY-MM-DD",
  "doute": "" or a short reason}}

Definitions:
- "reconnue" is true ONLY if the question resolves on whether the price of {nom(code)} is above or below ONE single
  threshold. False for ranges or buckets, several thresholds, returns or percentage changes, market capitalisation,
  ETF flows, volume, comparisons between assets, or anything else.
- "actif": "{code}" if the price in question is {nom(code)}; otherwise "autre".
- "forme": "a_la_date" if only the price on/at a given date or time counts; "atteint_avant" if YES as soon as the
  threshold is reached (touched) at any moment before the deadline; "reste" if YES requires the price to STAY above or
  below the threshold for a whole period (e.g. "never falls below", "remains above", "every day until").
- "juge": "cloture" if the criteria use daily closing / settlement prices; "seance" if any intraday price (high, low,
  any trade) counts. For "a_la_date", give the price used at that date (usually "cloture").
- "sens": "au_dessus" if YES requires the price to be or go above (or at/above) the threshold; "en_dessous" if YES
  requires it to be or go below.
- "echeance": the last date that counts for resolution.
- If anything is unclear, set "reconnue" to false and explain in "doute"."""


def _montants_titre(titre: str) -> list[float]:
    """Montants écrits dans le TITRE comme des montants : avec $, k ou M (spx.NUM), ou nombres à séparateurs de milliers
    (« 6,000 »). Ni les années ni les jours nus : le seuil d'une question de prix figure toujours dans son titre."""
    out = []
    for m in spx.NUM.finditer(titre or ""):
        v, s = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        try:
            x = float(v.replace(",", ""))
        except ValueError:
            continue
        out.append(x * (1e3 if s.lower() == "k" else 1e6 if s.lower() == "m" else 1))
    for m in re.finditer(r"(?<![\w.$])(\d{1,3}(?:,\d{3})+(?:\.\d+)?)(?![\w%])", titre or ""):
        out.append(float(m.group(1).replace(",", "")))
    return out


def _json(rep: str) -> dict | None:
    """Premier objet JSON de la réponse qui porte le champ « reconnue » (les blocs de réflexion ou notes autour, même
    avec des accolades, ne gênent pas)."""
    if not rep:
        return None
    dec = json.JSONDecoder()
    for i, c in enumerate(rep):
        if c != "{":
            continue
        try:
            d, _ = dec.raw_decode(rep[i:])
        except ValueError:
            continue
        if isinstance(d, dict) and "reconnue" in d:
            return d
    return None


# Garde-fou décidé par l'auteur (2026-12-11, 7 h 11) : une question « restera au-dessus / ne passera jamais sous » lue
# à tort comme « atteint avant » donnerait une fiche cohérente et un chiffre inversé, sans que le code le voie. Ces mots
# dans l'énoncé ne LISENT rien : ils font seulement taire la brique (la prévision du bot part).
VETO_RESTE = re.compile(r"\b(stays?|staying|remains?|remaining|never)\b", re.I)


def analyser(rep: str, code: str, titre: str, texte: str, jour: str, resolution: str | None,
             criteres: str | None = None) -> tuple[dict | None, str]:
    """Fiche du modèle vérifiée par le code → (lecture au format de seuils_prix.lire + « juge », motif) ;
    (None, motif du refus) sinon. `texte` : titre, critères et petits caractères (dates citées)."""
    d = _json(rep)
    if d is None:
        return None, "réponse illisible"
    if d.get("reconnue") is not True:
        return None, "non reconnue par le modèle" + (f" ({str(d.get('doute'))[:120]})" if d.get("doute") else "")
    if d.get("actif") != code:
        return None, "actif différent du repérage"
    f, j, s = d.get("forme"), d.get("juge"), d.get("sens")
    # titre et critères seulement : les petits caractères disent souvent « if the source remains unavailable »
    if VETO_RESTE.search(titre + "\n" + (criteres if criteres is not None else texte)):
        return None, "énoncé avec stay / remain / never : brique tue (garde-fou)"
    if f == "reste":
        return None, "question « reste au-dessus / au-dessous » : hors du modèle"
    if f not in FORMES or j not in JUGES or s not in SENS:
        return None, "champ de forme manquant ou hors liste"
    try:
        k = float(d.get("seuil"))
    except (TypeError, ValueError):
        return None, "seuil illisible"
    if not k > 0:
        return None, "seuil non positif"
    if not any(abs(x - k) <= TOLERANCE_SEUIL * k for x in _montants_titre(titre)):
        return None, "seuil absent des montants du titre"
    try:
        fin = date.fromisoformat(str(d.get("echeance"))[:10])
    except ValueError:
        return None, "échéance illisible"
    if fin <= date.fromisoformat(jour):
        return None, "échéance passée"
    if resolution:
        try:
            if fin > date.fromisoformat(resolution[:10]) + timedelta(days=MARGE_ECHEANCE_JOURS):
                return None, "échéance après la résolution prévue"
        except ValueError:
            pass
    import alphabet_pipeline as ap
    citees = []
    for x in ap.dates_citees(texte):
        try:
            citees.append(date.fromisoformat(x))
        except ValueError:
            pass
    proches = citees + ([date.fromisoformat(resolution[:10])] if resolution else [])
    if citees and not any(abs((fin - c).days) <= 1 for c in proches):
        return None, "échéance éloignée de toutes les dates du texte"
    if not citees:
        # deuxième relecture (2026-12-11) : sans date complète dans le texte (« by end of 2027 »), l'échéance doit
        # tomber à un jour près de la résolution prévue ; sans résolution connue, refus
        if not resolution or abs((fin - date.fromisoformat(resolution[:10])).days) > 1:
            return None, "échéance sans date du texte ni résolution proche"
    return {"actif": code, "k": k, "type": "date" if f == "a_la_date" else "touche", "au_dessus": s == "au_dessus",
            "juge": j, "echeance": fin.isoformat(), "lu_par": "modele"}, "lue"
