"""Comptage par l'historique : règle commune pour les questions « How many… ». BRANCHÉ : choix multiples ; comptes par
événement au pas suivant, comptes par période de temps jusqu'au 2ᵉ pas (banc à 2 pas, critère atteint, 17/12) — règle d'arrêt de l'auteur du 2026-12-17, 22 h 52, après la 5ᵉ relecture
(points_cdf, la voie numérique, a deux défauts bloquants : plantage à la publication sur les plages larges, masse du 0
faussée près d'une borne fermée ; elle n'est pas branchée).

Branchement décidé par l'auteur le 2026-12-17 à 22 h 21, après le banc préenregistré
(preenregistrements/comptage-historique.md, registre/comptage-historique.json : critère atteint, intervalle 80 % 0,830,
60 % 0,625 sur 133 622 questions fabriquées). Deux étapes :
1. EXTRACTION (modèle) : les valeurs passées du MÊME compte, au même pas (réunions, éditions, jours, semaines…), lues
   dans la recherche ; chaque valeur doit venir avec une citation. Le CODE vérifie que la citation figure telle quelle
   dans la recherche et que le nombre figure dans la citation ; au moins 5 valeurs vérifiées, sinon la règle se tait.
2. DISTRIBUTION (code) : exactement celle du banc (20 dernières valeurs, 90 % empirique + 10 % uniforme sur la plage
   élargie de moitié, entiers ou continu). Rien n'est réglé.
La distribution du modèle reste scellée à côté (journal-autres, « prediction_brute »).
"""
from __future__ import annotations

import json
import math
import re
from bisect import bisect_left, bisect_right
from datetime import date

FENETRE, MINI, POIDS_UNIF = 20, 5, 0.10
COMPTAGE = re.compile(r"^\s*how many\b", re.I)


def est_comptage(titre: str) -> bool:
    return bool(COMPTAGE.search(titre or ""))


# ---------------------------------------------------------------- étape 1 : extraction vérifiée
def consigne(titre: str, criteres: str, recherche: str, aujourd_hui: str = "") -> str:
    return f"""You read a forecasting question that asks for a COUNT, and research notes. You do NOT forecast.
Today is {aujourd_hui or 'unknown'}.
1. Give the counting period of the question (first and last day counted).
2. List the PAST values of exactly the same count, for the same kind of period as the question (previous meetings,
previous editions, previous days, weeks or months), that are stated in the research notes, with the last day of each
past period.

QUESTION: {titre}
RESOLUTION CRITERIA: {(criteres or '').strip()[:2500]}

RESEARCH NOTES:
{(recherche or '').strip()[:12000]}

Answer with ONE JSON object and nothing else:
{{"periode_question": {{"debut": "YYYY-MM-DD", "fin": "YYYY-MM-DD",
                       "genre": "event" if the count is per meeting, edition, game or other single event,
                                "window" if it is per day, week, month, quarter or year}},
  "valeurs": [{{"periode": "label of the past period", "fin_periode": "YYYY-MM-DD", "valeur": number,
               "citation": "exact words copied from the research notes that state this value"}}, ...]}}
Only values stated in the notes; same count, same definition, same period length. If fewer than 5 are stated, return
the ones you found."""


# 2026-12-17 (relecture) : la règle se tait sur les comptes de scrutin (sièges, voix, sondages), qui ne se répètent pas
# à l'identique d'une période à l'autre.
# 2026-12-18 (décision de l'auteur) : les votes dissidents ou contre (« dissenting votes », « votes against ») passent,
# comme « vote against » ; les voix d'une élection restent exclues.
SCRUTIN = re.compile(r"\b(seats?|(?<!dissenting )(?<!dissent )votes(?! against)|vote (?:cast|share)|electoral|elections?|"
                     r"polls?|polling|ballots?|delegates?|referend(?:um|a|ums))\b", re.I)


def exclue(titre: str) -> bool:
    return bool(SCRUTIN.search(titre or ""))


def _norm(s: str) -> str:
    s = (s or "").replace("\u00ad", "").replace("\u2019", "'").replace("\u00a0", " ")
    s = re.sub(r"[\u2010-\u2015\u2212]", "-", s)
    return re.sub(r"\s+", " ", s).strip().lower()


_MOTS_SURS = {0: "zero|none", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
              9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}


def _nombre_dans(x: float, citation: str) -> bool:
    """Le nombre figure dans la citation : chiffres entiers (« 1 » ne se lit pas dans « 1.5 », ni « 12 » dans
    « 12,500 »), ou mot sûr ; « no » et « one » seulement si la citation ne contient aucun chiffre."""
    if float(x).is_integer():
        n = int(x)
        formes = {f"{n}", f"{n:,}"}
    else:
        formes = {f"{x:g}", f"{x:.1f}", f"{x:.2f}"}
    mois = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+"
    for f in formes:
        # ni partie d'un autre nombre, ni ordinal (12th), ni pourcentage, ni jour d'une date (March 15)
        if re.search(r"(?<![\d.,])(?<!" + "|".join(("jan ", "feb ", "mar ", "apr ", "may ", "jun ", "jul ", "aug ", "sep ",
                                                    "oct ", "nov ", "dec ")) + r")" + re.escape(f)
                     + r"(?![\d]|[.,]\d|st\b|nd\b|rd\b|th\b|\s?%|\s?percent)", citation) and not re.search(
                         r"\b" + mois + re.escape(f) + r"\b", citation):
            return True
    if float(x).is_integer():
        n = int(x)
        if n in _MOTS_SURS and re.search(r"\b(" + _MOTS_SURS[n] + r")\b", citation):
            return True
        if not re.search(r"\d", citation):
            if n == 0 and re.search(r"\bno\b", citation):
                return True
            if n == 1 and re.search(r"\b(one|a single)\b(?! of\b)(?!-)", citation):
                return True
    return False


def _mots(s: str) -> set[str]:
    return {m for m in re.findall(r"[a-z]{3,}|\d+", s) if m not in {"the", "and", "meeting", "period", "edition"}}


def _date(s) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def lire(rep: str, recherche: str, aujourd_hui: str = "", resolution: str | None = None) -> dict:
    """Lecture vérifiée par le code. Rend {"valeurs": [...], "citations": [...], "motif": None | raison du silence}.
    Admis : citation telle quelle dans la recherche, qui ne chevauche aucune citation déjà prise (un passage ne justifie
    qu'une valeur) ; nombre dans la citation (pas une année) ; période et date de fin non répétées. Silence (valeurs
    vides) si : la période de la question est illisible ou finit après la résolution de la question ; le compte a déjà
    commencé ; une valeur passée finit après aujourd'hui ; l'historique a des trous (écart max > 1,6 × écart min) ; la
    question n'est pas le pas qui suit la dernière valeur (fin de la question − dernière fin > 1,5 pas, comme au
    banc) ; ou, pour un compte par fenêtre de temps, la durée de la question diffère du pas de plus de 50 %."""
    vide = {"valeurs": [], "citations": [], "motif": None}
    m = re.search(r"\{.*\}", rep or "", re.S)
    try:
        x = json.loads(m.group(0)) if m else None
    except ValueError:
        return {**vide, "motif": "réponse illisible"}
    if not isinstance(x, dict) or not isinstance(x.get("valeurs"), list):
        return {**vide, "motif": "réponse illisible"}
    T = _norm(recherche)
    jour = _date(aujourd_hui)
    pq = x.get("periode_question") if isinstance(x.get("periode_question"), dict) else {}
    deb, fin = _date(pq.get("debut")), _date(pq.get("fin"))
    if jour is None or deb is None or fin is None or fin < deb:
        return {**vide, "motif": "période de la question illisible"}
    res = _date(resolution)
    if res is not None and (fin - res).days > 3:
        return {**vide, "motif": f"période de la question ({fin}) après sa résolution ({res})"}
    if deb <= jour:
        return {**vide, "motif": "compte déjà commencé"}
    lus, vues, fins, spans = [], set(), set(), []
    for v in x["valeurs"]:
        if not isinstance(v, dict) or isinstance(v.get("valeur"), bool):
            continue
        try:
            val = float(v.get("valeur"))
        except (TypeError, ValueError):
            continue
        c = _norm(str(v.get("citation") or ""))
        per = _norm(str(v.get("periode") or ""))
        f_ = _date(v.get("fin_periode"))
        if (not math.isfinite(val) or val < 0 or len(c) < 8 or c not in T or not _nombre_dans(val, c) or (per and per in vues)
                or f_ is None or f_ in fins):
            continue
        if f_ >= jour or f_ >= deb:
            return {**vide, "motif": "valeur passée datée après aujourd'hui"}
        if float(val).is_integer() and 1900 <= val <= 2100 and (
                str(int(val)) in per or int(val) == f_.year
                or re.search(r"\b(in|since|by|during|until|year|fy|from|to)\s+" + str(int(val)) + r"\b", c)):
            continue                                         # une année, pas le compte
        place = None                                         # une occurrence libre de la citation dans la recherche
        k = T.find(c)
        while k >= 0:
            if all(k + len(c) <= a or k >= b for a, b in spans):
                place = (k, k + len(c))
                break
            k = T.find(c, k + 1)
        if place is None:
            continue                                         # passage déjà pris : une seule valeur par passage
        spans.append(place)
        vues.add(per)
        fins.add(f_)
        lus.append((f_, val, v.get("citation")))
    lus.sort(key=lambda z: z[0])                             # ordre par date de fin, pas l'ordre rendu
    lus = lus[-FENETRE:]
    if len(lus) >= 2:
        ec = sorted((b[0] - a[0]).days for a, b in zip(lus, lus[1:]))
        p_ = ec[len(ec) // 2]
        if ec[0] <= 0 or ec[-1] > 1.6 * ec[0]:
            return {**vide, "motif": f"historique à trous (écarts de {ec[0]} à {ec[-1]} j)"}
        tol = 1.5 if pq.get("genre") == "event" else 2.5     # fenêtres : jusqu'au 2ᵉ pas (banc à 2 pas, critère atteint)
        if (fin - lus[-1][0]).days > tol * p_:              # comme aux bancs : pas suivant (événements) ou 2ᵉ pas
            return {**vide, "motif": f"la question n'est pas le pas suivant (dernière valeur {lus[-1][0]}, pas {p_} j)"}
        longueur = (fin - deb).days + 1
        if pq.get("genre") != "event" and not (0.5 * p_ <= longueur <= 1.5 * p_):
            return {**vide, "motif": f"horizon différent du pas (période {longueur} j, pas {p_} j)"}
    return {"valeurs": [z[1] for z in lus], "citations": [z[2] for z in lus], "motif": None,
            "genre": "event" if pq.get("genre") == "event" else "window"}


def verifier(rep: str, recherche: str, aujourd_hui: str = "", resolution: str | None = None) -> list[float]:
    return lire(rep, recherche, aujourd_hui, resolution)["valeurs"]


def heures_par_jour(titre: str) -> bool:
    """« How many hours … per day / in a day / on <date> » : le compte est borné à 24 (comme au banc)."""
    t = titre or ""
    return bool(re.search(r"\bhow many hours\b", t, re.I)) and bool(
        re.search(r"\b(per day|a day|in one day|on (?:\w+ )?\d{1,2}|on (?:january|february|march|april|may|june|july|"
                  r"august|september|october|november|december))\b", t, re.I))


# ---------------------------------------------------------------- étape 2 : distribution (identique au banc)
def bornes(vals: list[float], entier: bool, plafond: float | None = None) -> tuple[float, float]:
    mn, mx = min(vals), max(vals)
    demi = (mx - mn) / 2 if mx > mn else max(1.0, 0.1 * mx)
    lo, hi = max(0.0, mn - demi), mx + demi
    if plafond is not None:
        hi = min(hi, plafond)
    if entier:
        lo, hi = math.ceil(lo), math.floor(hi)
        hi = max(hi, lo)
    return lo, hi


def cdf(vals: list[float], plafond: float | None = None, continu: bool = False):
    """F(x) = P(X ≤ x) et F_gauche(x) = P(X < x). Continu forcé pour les heures (comme au banc)."""
    entier = not continu and all(float(v).is_integer() for v in vals)
    s = sorted(vals)
    n = len(s)
    lo, hi = bornes(vals, entier, plafond)
    if entier:
        m = int(hi - lo + 1)

        def unif(x: float, strict: bool) -> float:
            k = math.ceil(x) - 1 if strict else math.floor(x)
            return 0.0 if k < lo else 1.0 if k >= hi else (k - lo + 1) / m
    else:
        def unif(x: float, strict: bool) -> float:
            return 0.0 if x < lo else 1.0 if x >= hi else (x - lo) / (hi - lo) if hi > lo else 1.0

    def F(x: float) -> float:
        return (1 - POIDS_UNIF) * bisect_right(s, x) / n + POIDS_UNIF * unif(x, False)

    def Fg(x: float) -> float:
        return (1 - POIDS_UNIF) * bisect_left(s, x) / n + POIDS_UNIF * (unif(x, True) if entier else unif(x, False))
    return F, Fg, entier, lo, hi


def percentiles(vals: list[float], ps=(0.1, 0.2, 0.4, 0.6, 0.8, 0.9),
                plafond: float | None = None, continu: bool = False) -> list[tuple[float, float]]:
    """Quantiles de la distribution : plus petit entier (ou réel, par dichotomie) x tel que F(x) ≥ p. Pour les comptes
    entiers, ex aequo écartés d'un demi-pas pour une suite strictement croissante (exigée par Metaculus)."""
    F, _, entier, lo, hi = cdf(vals, plafond, continu)
    out = []
    for p in ps:
        if entier:
            x = int(lo)
            while F(x) < p and x < hi:
                x += 1
            out.append([p, float(x)])
        else:
            a, b = lo, hi
            for _ in range(60):
                c = (a + b) / 2
                a, b = (c, b) if F(c) < p else (a, c)
            out.append([p, b])
    pas = 0.5 if entier else max(hi - lo, 1e-9) * 1e-3    # écart à l'échelle des valeurs
    for i in range(1, len(out)):              # suite strictement croissante
        if out[i][1] <= out[i - 1][1]:
            out[i][1] = out[i - 1][1] + pas / (len(out) - i + 1)
    if plafond is not None and out[-1][1] > hi:              # jamais au-dessus du plafond : écart vers le bas
        out[-1][1] = hi
        for i in range(len(out) - 2, -1, -1):
            if out[i][1] >= out[i + 1][1]:
                out[i][1] = out[i + 1][1] - pas / (i + 2)
    return [(p, x) for p, x in out]


def points_cdf(vals: list[float], plafond: float | None = None, continu: bool = False) -> list[tuple[float, float]]:
    """Points (probabilité cumulée, valeur) à poster : la fonction de répartition du banc elle-même, pas 6 quantiles.
    Comptes entiers (plage ≤ 150) : un point à chaque limite de case, (F(k), k + 0,5), si bien que la masse postée
    sur chaque entier vaut celle du banc (relecture du 17/12 : 6 quantiles déplaçaient la masse d'un demi-pas).
    Sinon : les quantiles 1 % … 99 % ; les sauts (valeurs répétées) sont gardés, la bibliothèque les écarte elle-même."""
    F, _, entier, lo, hi = cdf(vals, plafond, continu)
    lo, hi = float(lo), float(hi)
    if entier and hi - lo <= 150:
        pts = [(F(k), k + 0.5) for k in range(int(lo) - 1, int(hi) + 1)]
    else:
        pts = []
        for i in range(1, 100):
            p = i / 100
            a, b = lo, hi
            for _ in range(60):
                m = (a + b) / 2
                a, b = (m, b) if F(m) < p else (a, m)
            pts.append((p, b))
    out: list[tuple[float, float]] = []
    for p, x in pts:
        p = min(max(p, 0.0005), 0.9995)
        if not out or (p - out[-1][0] >= 5e-5 and x >= out[-1][1]):
            out.append((p, x))
    return [z for i, z in enumerate(out) if not (0 < i < len(out) - 1 and out[i - 1][1] == z[1] == out[i + 1][1])]


# ---------------------------------------------------------------- choix multiples : options → intervalles d'entiers
MOTS = {"zero": 0, "none": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_N = r"(\d[\d,]*|zero|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def _n(s: str) -> int:
    s = s.lower().replace(",", "")
    return MOTS[s] if s in MOTS else int(s)


def intervalle(option: str) -> tuple[float, float] | None:
    """(bas, haut) inclusifs d'une option de comptage, ou None si l'option ne se lit pas."""
    o = _norm(option).strip(" .")
    for rx, f in ((rf"^{_N}\s*(?:-|to|–)\s*{_N}$", lambda a, b: (_n(a), _n(b))),
                  (rf"^(?:{_N}\s*(?:\+|or more|or greater|or above))$", lambda a: (_n(a), math.inf)),
                  (rf"^(?:more than|over|greater than|above)\s+{_N}$", lambda a: (_n(a) + 1, math.inf)),
                  (rf"^at least\s+{_N}$", lambda a: (_n(a), math.inf)),
                  (rf"^{_N}\s*(?:or fewer|or less|or below)$", lambda a: (-math.inf, _n(a))),
                  (rf"^(?:fewer than|less than|under|below)\s+{_N}$", lambda a: (-math.inf, _n(a) - 1)),
                  (rf"^at most\s+{_N}$", lambda a: (-math.inf, _n(a))),
                  (rf"^{_N}$", lambda a: (_n(a), _n(a)))):
        m = re.match(rx, o)
        if m:
            return f(*m.groups())
    return None


def options_lisibles(options: list[str]) -> list[tuple[str, tuple[float, float]]] | None:
    """Options lues en intervalles d'entiers disjoints et contigus couvrant de 0 (ou moins) à l'infini ; sinon None.
    Vérifié AVANT d'appeler le modèle (rien n'est dépensé si les options ne s'y prêtent pas)."""
    I = [(o, intervalle(o)) for o in options]
    if not I or any(iv is None for _, iv in I):
        return None
    tri = sorted(I, key=lambda z: z[1][0])
    if not (tri[0][1][0] <= 0) or tri[-1][1][1] != math.inf:
        return None
    for (_, a), (_, b) in zip(tri[:-1], tri[1:]):
        if b[0] != a[1] + 1:
            return None
    return I


def repartition(vals: list[float], options: list[str], plafond: float | None = None,
                continu: bool = False) -> dict[str, float] | None:
    """Probabilités par option, si TOUTES les options se lisent (options_lisibles) ; sinon None (la règle se tait)."""
    if not vals or continu or not all(float(v).is_integer() for v in vals):
        return None
    I = options_lisibles(options)
    if I is None:
        return None
    F, _, _, _, _ = cdf(vals, plafond)                   # options d'entiers seulement
    p = {}
    for o, (a, b) in I:
        haut = 1.0 if b == math.inf else F(b)
        bas = 0.0 if a == -math.inf or a <= 0 else F(a - 1)
        p[o] = max(haut - bas, 0.0)
    t = sum(p.values())
    if t <= 0:
        return None
    p = {o: max(0.001, v / t) for o, v in p.items()}          # plancher, puis somme ramenée à 1
    t = sum(p.values())
    return {o: v / t for o, v in p.items()}


def ligne_commentaire(vals: list[float]) -> str:
    return (f"\n\nCount rule (coded): {len(vals)} past values of the same count, each quoted from the research and "
            f"checked by code (last: {', '.join(f'{v:g}' for v in vals[-5:])}); distribution built by code from them "
            f"(calibrated on 133,622 historical count questions: 80% range held 0.83 of outcomes).")
