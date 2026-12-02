"""Lecture d'une question par règles, sans modèle de langue (palier 1 du plan des fiches de procédure ;
preenregistrements/lecture-regles-famille1.md, 2026-12-02).

Entrée : uniquement le texte vu par le bot (question, critères de résolution, contexte, critères de la plateforme).
Sortie : un dictionnaire de champs ; un champ absent veut dire « l'extracteur s'abstient ».

    from lecture_regles import lire
    lire({"question": "...", "resolution_criteria": "...", "background": "...", "market_info_resolution_criteria": "..."})
"""
from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

MOIS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MOIS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
MOIS.update({"sept": 9})
MOIS_FR = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
           "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
NOM_MOIS = "|".join(sorted(list(MOIS) + list(MOIS_FR), key=len, reverse=True))

R_FRED = re.compile(r"fred\.stlouisfed\.org/series/([A-Za-z0-9_.\-]+)")
R_DBN = re.compile(r"db\.nomics\.world/([^\s)\]>\"']+)")
R_YF = re.compile(r"finance\.yahoo\.com/quote/([A-Za-z0-9.\-^=]+)")
R_ACLED = re.compile(r"more (?:than ten times as many )?(?:'([^']+)'|(fatalities)) in (.+?) for the 30 days", re.I)


def _texte(q: dict, *cles) -> str:
    return " ".join(str(q.get(k) or "") for k in cles if str(q.get(k) or "") not in ("", "N/A"))


def gabarit(q: dict) -> str:
    t = _texte(q, "question", "resolution_criteria")
    if R_FRED.search(t):
        return "fred"
    if R_DBN.search(t):
        return "dbnomics"
    if R_YF.search(t) and ("market close price" in t or "rate of return" in t):
        return "yfinance"
    if "ACLED" in t and R_ACLED.search(t):
        return "acled"
    return "plateforme"


def serie(q: dict, gab: str) -> str | None:
    t = _texte(q, "question", "resolution_criteria")
    if gab == "fred":
        m = R_FRED.search(t)
        return m.group(1).rstrip(".") if m else None
    if gab == "dbnomics":
        m = R_DBN.search(t)
        if not m:
            return None
        chemin = m.group(1).rstrip(".")
        parts = chemin.split("/")
        return "_".join(parts) if len(parts) >= 3 else chemin
    return None


def titres(q: dict) -> str | None:
    t = _texte(q, "resolution_criteria", "question")
    vus = []
    for s in R_YF.findall(t):
        s = s.rstrip(".")
        if s not in vus:
            vus.append(s)
    return "_".join(vus) if vus else None


def acled(q: dict) -> dict | None:
    m = R_ACLED.search(q.get("question") or "")
    return {"evenement": m.group(1) or m.group(2).lower(), "pays": m.group(3).strip()} if m else None


# --------------------------------------------------------------------------- date limite (plateformes)

def _fin_mois(a: int, m: int) -> date:
    return date(a, m, calendar.monthrange(a, m)[1])


def _dates_explicites(t: str):
    """(date, position, forme) pour chaque date écrite."""
    out = []
    for m in re.finditer(r"\b(2[01]\d\d)-(\d\d)-(\d\d)\b", t):
        try:
            out.append((date(int(m[1]), int(m[2]), int(m[3])), m.start(), "iso"))
        except ValueError:
            pass
    for m in re.finditer(rf"\b({NOM_MOIS})\.? (\d{{1,2}})(?:st|nd|rd|th)?,? (20\d\d)\b", t, re.I):
        mo = MOIS.get(m[1].lower()) or MOIS_FR.get(m[1].lower())
        try:
            out.append((date(int(m[3]), mo, int(m[2])), m.start(), "mjA"))
        except (ValueError, TypeError):
            pass
    for m in re.finditer(rf"\b(\d{{1,2}})(?:er)? ({NOM_MOIS}) (20\d\d)\b", t, re.I):
        mo = MOIS.get(m[2].lower()) or MOIS_FR.get(m[2].lower())
        try:
            out.append((date(int(m[3]), mo, int(m[1])), m.start(), "jmA"))
        except (ValueError, TypeError):
            pass
    return out


def date_limite(q: dict) -> str | None:
    """Date à laquelle la question se ferme, d'après le titre d'abord, puis les critères de la plateforme."""
    titre = (q.get("question") or "").strip()
    for t in (titre, _texte(q, "market_info_resolution_criteria", "resolution_criteria")):
        d = _limite_dans(t)
        if d:
            return d.isoformat()
    return None


def _limite_dans(t: str) -> date | None:
    if not t:
        return None
    tl = t.lower()
    # « before January 1, 2027 » → la veille ; « by/on/before DATE » → DATE
    expl = _dates_explicites(t)
    for d, pos, _ in expl:
        avant = tl[max(0, pos - 12):pos]
        if re.search(r"before\s*$|avant( le)?\s*$|prior to\s*$", avant):
            return d - timedelta(days=1) if d.month == 1 and d.day == 1 else d
    if expl:
        return max(d for d, _, _ in expl)
    m = re.search(rf"\b(?:by|before|in|through|until|end of|by the end of)\s+({NOM_MOIS})\s+(20\d\d)\b", t, re.I)
    if m:
        mo = MOIS.get(m[1].lower()) or MOIS_FR.get(m[1].lower())
        a = int(m[2])
        if re.search(r"before\s+$", tl[:m.start(1)][-8:]):
            return _fin_mois(a, mo - 1) if mo > 1 else date(a - 1, 12, 31)
        return _fin_mois(a, mo)
    m = re.search(r"\bQ([1-4])\s+(20\d\d)\b", t)
    if m:
        return _fin_mois(int(m[2]), int(m[1]) * 3)
    m = re.search(r"\b(?:before)\s+(20\d\d)\b", t, re.I)
    if m:
        return date(int(m[1]) - 1, 12, 31)
    m = re.search(r"\b(?:by|in|during|through|end of|by the end of|until)\s+(20\d\d)\b", t, re.I)
    if m:
        return date(int(m[1]), 12, 31)
    return None


def lire(q: dict) -> dict:
    g = gabarit(q)
    out: dict = {"gabarit": g}
    if g in ("fred", "dbnomics"):
        s = serie(q, g)
        if s:
            out["serie"] = s
    elif g == "yfinance":
        s = titres(q)
        if s:
            out["titres"] = s
    elif g == "acled":
        a = acled(q)
        if a:
            out.update(a)
    else:
        d = date_limite(q)
        if d:
            out["date_limite"] = d
    return out


# --------------------------------------------------------------------------- seuil, sens, unité (famille 1)
# preenregistrements/lecture-seuils-famille1.md : règles écrites sur le développement seulement, après les étiquettes du
# professeur. Tant qu'elles ne sont pas écrites, l'extracteur s'abstient.

def lire_seuil(q: dict) -> dict:
    return {}
