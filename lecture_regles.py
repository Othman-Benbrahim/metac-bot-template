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
           "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12,
           # reprise (2026-12-02) : espagnol et portugais
           "enero": 1, "febrero": 2, "marzo": 3, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9,
           "octubre": 10, "noviembre": 11, "diciembre": 12, "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3,
           "maio": 5, "junho": 6, "julho": 7, "setembro": 9, "outubro": 10, "dezembro": 12}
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
    for m in re.finditer(rf"\b({NOM_MOIS})\.? (\d{{1,2}})(?:st|nd|rd|th)?,? (2[0-9]\d\d)\b", t, re.I):
        mo = MOIS.get(m[1].lower()) or MOIS_FR.get(m[1].lower())
        try:
            out.append((date(int(m[3]), mo, int(m[2])), m.start(), "mjA"))
        except (ValueError, TypeError):
            pass
    for m in re.finditer(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(2[0-9]\d\d)\b", t):
        try:
            out.append((date(int(m[3]), int(m[2]), int(m[1])), m.start(), "j.m.A"))
        except ValueError:
            pass
    for m in re.finditer(rf"\b(\d{{1,2}})(?:er)? (?:de )?({NOM_MOIS}) (?:de )?(2[0-9]\d\d)\b", t, re.I):
        mo = MOIS.get(m[2].lower()) or MOIS_FR.get(m[2].lower())
        try:
            out.append((date(int(m[3]), mo, int(m[1])), m.start(), "jmA"))
        except (ValueError, TypeError):
            pass
    return out


MOT_ECHEANCE = r"(before|by|prior to|no later than|on or before|until|till|through|thru|by the end of|end of|" \
               r"before the end of|ending|ends?|and|to|in|during|on|as of|at|for|for the year|antes del?|para|en|a finales de|" \
               r"até|até o fim de|até o final de|no fim de|d'ici|avant|fin|fin de|à la fin de|do|do konce roku|v roce|" \
               r"until at least|through at least)"
R_AN = r"(2[0-9]\d\d)"


def date_limite(q: dict) -> str | None:
    """Échéance : dernier jour où l'événement peut compter pour OUI (amendement 3, 2026-12-02).
    Les critères priment sur le titre quand ils donnent une échéance marquée (« before », « by », « no later than »)."""
    titre = (q.get("question") or "").strip()
    crit = _texte(q, "market_info_resolution_criteria", "resolution_criteria")
    dc = _echeance_marquee(crit, strict=True)
    dt = _echeance_marquee(titre, strict=False)
    if dc and dt and re.search(rf"\b(for|in)\s+(the month of\s+)?({NOM_MOIS})\.?,?\s+{R_AN}\b", titre, re.I) and \
       0 < (dc - dt).days <= 60:
        dc = dt                                          # reprise : série mensuelle, le mois mesuré prime sur la publication
    d = dc or dt
    return d.isoformat() if d else None


def _apres_before(d: date, avant: str, jour_precis: bool) -> date:
    """« before DATE » → la veille ; « before AAAA » → 31 décembre AAAA−1 (géré par l'appelant)."""
    if re.search(r"(before|prior to|antes del?)\s*(the\s*)?(end of\s*)?$", avant) and \
       not re.search(r"(end of|on or before)\s*$", avant) and jour_precis:
        return d - timedelta(days=1)
    return d


def _echeance_marquee(t: str, strict: bool, tous: bool = False):
    """Date la plus tardive précédée d'un mot d'échéance. strict : n'accepter que les marques fortes (critères)."""
    if not t:
        return None
    tl = t.lower()
    forts = r"(before|by|prior to|no later than|on or before|until|till|through|by the end of|before the end of|" \
            r"end of|on|antes del?|a finales de|até|do|until at least|between [^.]{0,40}? and)"
    marque = forts if strict else MOT_ECHEANCE
    cands: list[tuple[int, date]] = []
    for d, pos, _ in _dates_explicites(t):                  # dates complètes
        avant = tl[max(0, pos - 40):pos]
        if re.search(r"between\s*(the\s*)?$|from\s*$", avant):
            continue                                         # borne basse d'un intervalle
        if re.search(r"between [^.]{0,60}?\b(and|to)\s*(the\s*)?$|\bto\s*$", avant) and (d.month, d.day) == (1, 1):
            cands.append((pos, d - timedelta(days=1)))       # « between 2021 and January 1, 2030 » : borne exclue
        elif re.search(rf"\b{marque}\s*(the\s*)?$", avant):
            cands.append((pos, _apres_before(d, avant, True)))
    for m in re.finditer(rf"\b({NOM_MOIS})\.?,?\s+(?:of\s+|de\s+)?{R_AN}\b", t, re.I):   # mois et année
        if re.match(r"\s*\d", t[m.end(1):m.end(1) + 3]) and re.match(r"\s*\d{1,2}\b(?!\d)", t[m.end(1):m.end(1) + 4]):
            continue                                         # « March 3, 2027 » : déjà vu comme date complète
        mo = MOIS.get(m[1].lower()) or MOIS_FR.get(m[1].lower())
        a = int(m[2])
        avant = tl[max(0, m.start() - 40):m.start()]
        if not mo:
            continue
        if not re.search(rf"\b{marque}\s*(the\s*)?$", avant):
            if not strict and re.search(r"(^|will|is|be)\s*$", avant.strip() + " "[:0]):
                cands.append((m.start(), _fin_mois(a, mo)))   # « Will July 2026 be the warmest » : le mois nommé
            continue
        if re.search(r"(before|prior to|antes del?)\s*(the\s*)?$", avant) and not re.search(r"end of\s*$", avant):
            cands.append((m.start(), _fin_mois(a, mo - 1) if mo > 1 else date(a - 1, 12, 31)))
        else:
            cands.append((m.start(), _fin_mois(a, mo)))
    for m in re.finditer(rf"\bQ([1-4])\s+{R_AN}\b", t):
        avant = tl[max(0, m.start() - 40):m.start()]
        if re.search(rf"\b{marque}\s*(the\s*)?$", avant) or not strict:
            q_, a = int(m[1]), int(m[2])
            if re.search(r"before\s*(the\s*)?$", avant):
                cands.append((m.start(), _fin_mois(a, 3 * q_ - 3) if q_ > 1 else date(a - 1, 12, 31)))
            else:
                cands.append((m.start(), _fin_mois(a, 3 * q_)))
    for m in re.finditer(rf"\b{R_AN}\b", t):                  # année seule
        debut, fin = t[max(0, m.start() - 1):m.start()], t[m.end():m.end() + 1]
        if (debut in ("-", "/", "–") and not re.search(r"\b(mid|early|late)-$", tl[max(0, m.start() - 6):m.start()])) or \
           fin in ("-", "/", "–") or re.match(r"\s*(usd|dollars|\$|rates?|levels?|baseline)", tl[m.end():m.end() + 10]):
            continue                                         # plage d'années, année de référence
        avant = tl[max(0, m.start() - 40):m.start()]
        if re.search(rf"({NOM_MOIS})\.?\s*(\d{{1,2}}(st|nd|rd|th)?,?\s*)?$", avant) or re.search(r"\bq[1-4]\s*$", avant):
            continue                                         # déjà lue avec son mois
        if re.search(r"(compared (with|to)|than( in)?|since|from|those in|relative to|in \d{4} usd|(?<!end )of|born before|born in)\s*$", avant):
            continue
        if re.match(r"\s+(the\s+)?([A-Z][a-z]+|[A-Z]{2,}\b|us |u\.s\.|presidential|general|federal|olympics?|elections?|world cup|cup|season|"
                    r"census|games|survey|budget|fiscal)", t[m.end():m.end() + 16]) and not re.match(r"\s+(AD|CE)\b", t[m.end():m.end() + 4]):
            if not strict:                               # reprise : l'année d'un événement daté → 31 décembre (convention)
                cands.append((m.start(), date(int(m[1]), 12, 31)))
            continue
        if not strict and re.search(r"\b[A-Z][A-Za-z]+\s$", t[max(0, m.start() - 25):m.start()]) and \
           not re.search(rf"\b{MOT_ECHEANCE}\s*(the\s*)?$", avant):
            cands.append((m.start(), date(int(m[1]), 12, 31)))   # « Eurovision Song Contest 2026 » : année d'un événement
            continue
        a = int(m[1])
        if re.search(r"\b(mid|middle of|early|late|end of|beginning of|start of)[- ]?\s*(the\s*)?$", avant) and \
           re.search(r"\b(mid|middle of|early|late)[- ]?\s*$", avant):
            k = re.search(r"\b(mid|middle of|early|late)[- ]?\s*$", avant).group(1)
            fin_partie = {"mid": date(a, 6, 30), "middle of": date(a, 6, 30), "early": date(a, 3, 31), "late": date(a, 12, 31)}[k]
            if re.search(r"(before|prior to)\s*(the\s*)?(mid|middle of|early|late)", avant):
                fin_partie = {"mid": date(a, 6, 29), "middle of": date(a, 6, 29), "early": date(a - 1, 12, 31),
                              "late": date(a, 9, 30)}[k]
            cands.append((m.start(), fin_partie))        # reprise : « mid-2027 » → 30 juin (convention)
            continue
        if re.search(r"(before|prior to|antes del?)\s*(the\s*)?(start of\s*)?$", avant) and not re.search(r"end of\s*$", avant):
            cands.append((m.start(), date(a - 1, 12, 31)))
        elif re.search(rf"\b{marque}\s*(the\s*)?(year\s*)?$", avant):
            cands.append((m.start(), date(a, 12, 31)))
    if tous:                                              # petit modèle : tous les candidats, avec leur position
        return cands
    if not cands:
        return None
    garde = []
    for pos, d in cands:                                  # écarter les clauses d'annulation ou de délai de résolution
        debut = max(t.rfind(".", 0, pos), t.rfind("\n", 0, pos)) + 1
        phrase = tl[debut:pos]
        if re.search(r"ambigu|annul|delay|postpon|negatively|\bno\b\W*$|does not|do not|did not|not be awarded|"
                     r"will not|isn't|is not|fails? to|classification|published|issued|reported", phrase):
            continue
        garde.append((pos, d))
    if not garde:
        return None
    return garde[0][1]                                   # la première échéance marquée : la condition principale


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

MOTS_NOMBRES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
ECHELLE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "millions": 1e6, "b": 1e9, "bn": 1e9,
           "billion": 1e9, "billions": 1e9, "t": 1e12, "tn": 1e12, "trillion": 1e12, "trillions": 1e12}
R_NOMBRE = re.compile(
    r"(?P<avant>[$€£¥]|usd\s*|eur\s*)?(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<ech>k|m|mn|b|bn|t|tn|thousand|millions?|billions?|trillions?)\b)?"
    r"\s*\+?\s*(?P<apres>%|percent\b|per cent\b|bps\b|basis points\b|bp\b|°c|°f)?", re.I)
HAUT = r"(above|over|exceed\w*|more than|greater than|higher than|at least|or more|or higher|reach\w*|hit\w*(?: \(high\))?|" \
       r"surpass\w*|top|break\w*|climb\w*|rise to|rises to|más de|superar\w*|supera\w*|≥|>=|>)"
BAS = r"(below|under|less than|fewer than|lower than|at most|or less|or lower|dip\w*|drop\w* to|fall\w* to|fall below|" \
      r"hit\w* \(low\)|menos de|≤|<=|<)"
EGAL = r"(exactly|between|be \d|equal to|=)"
REMPLISSAGE = r"(\s+(to|at|of|an|a|the|average|level|mark|price|new|high|low|record))*"


def _valeur(m) -> float | None:
    try:
        v = float(m.group("n").replace(",", ""))
    except ValueError:
        return None
    e = (m.group("ech") or "").lower()
    return v * ECHELLE.get(e, 1)


def _est_annee_ou_date(t: str, m) -> bool:
    n = m.group("n").replace(",", "")
    if m.group("avant") or m.group("apres") or m.group("ech"):
        return False
    if re.fullmatch(r"(19|20|21)\d\d", n):
        return True
    if re.search(rf"({NOM_MOIS})\.?\s*$", t[max(0, m.start() - 12):m.start()].lower()) or \
       re.match(rf"^(st|nd|rd|th)?,?\s*({NOM_MOIS})", t[m.end():m.end() + 14].lower()):
        return True
    pre = t[max(0, m.start() - 10):m.start()].lower()
    if re.search(r"(sha|gpt|claude|iphone|ps|xbox|windows|python|covid)[- ]?$", pre) or \
       re.search(r"\b(h\dn|h|q|im|f|m|o)$", pre):
        return True                                    # noms de produits, de virus ou de trimestres (SHA-256, H5, Q3, IM1)
    if re.fullmatch(r"\d{4}", n) and re.search(r"\b(before|by|in|until|after|since|of|from|through)\s*$", pre):
        return True                                    # « before 2200 » : une année
    if re.match(r"^(st|nd|rd|th)\b", t[m.end():m.end() + 3].lower()):
        return True                                    # 68th, 2nd : rang d'édition
    if re.match(r"^\s*(days?|weeks?|months?|years?|hours?|quarters?)\b", t[m.end():m.end() + 10].lower()) and \
       re.search(r"(within|next|in|after|over|last|past|following|first)\s*(the\s*)?(next\s*)?$",
                 t[max(0, m.start() - 22):m.start()].lower().strip()):
        return True                                    # « within 60 days » : fenêtre de temps, pas un seuil
    voisin = t[max(0, m.start() - 12):m.end() + 12].lower()
    if "-" in voisin and re.search(r"\d{4}-\d{2}", voisin):
        return True                                    # date ISO
    return False


def _regle_resolution(t: str, m) -> bool:
    """« (50% if neither …) » : une règle de résolution, pas un seuil."""
    return bool(re.search(r"\(\s*$", t[max(0, m.start() - 2):m.start()]) and re.match(r"^\s*if\b", t[m.end():m.end() + 6].lower()))


def unite_bp(m) -> bool:
    return (m.group("apres") or "").lower() in ("bps", "basis points", "bp")


def lire_seuil(q: dict) -> dict:
    """Seuil, sens et unité d'après le TITRE (règles écrites sur le développement, 2026-12-02)."""
    t = (q.get("question") or "").strip()
    t = re.sub(r"\b(at least|more than|fewer than|less than|over|under|exactly)\s+(one|two|three|four|five|six|seven|eight|nine|ten)\b",
               lambda m: f"{m.group(1)} {MOTS_NOMBRES[m.group(2).lower()]}", t, flags=re.I)
    t = re.sub(r"\bmore than (one )?half\b", "more than 50%", t, flags=re.I)
    tl = t.lower()
    if re.search(r"\bno (fed )?(rate cuts?|rate hikes?|change in (fed )?interest rates?)\b", tl):
        return {}                                        # reprise : « no change » n'a pas de seuil (convention)
    cands = [m for m in R_NOMBRE.finditer(t) if not _est_annee_ou_date(t, m) and not _regle_resolution(t, m)]
    if not cands:
        return {}
    m = None
    marques = []
    for c in cands:                                     # les nombres rattachés à un comparateur
        avant = tl[max(0, c.start() - 30):c.start()]
        suite = tl[c.end():c.end() + 14]
        if re.search(rf"{HAUT}|{BAS}|{EGAL}", avant) or c.group("avant") or c.group("apres") or \
           re.match(r"^\s*(\+|or more|or higher|or greater|or above|or fewer|or less|or lower)", suite) or \
           (c.group("ech") and re.search(r"\+", t[c.end() - 1:c.end() + 1])):
            marques.append(c)
    if marques:
        m = marques[0]
        der = marques[-1]                                # reprise : deux nombres, celui qui décide l'issue finale
        if len(marques) > 1 and re.match(r"^\s*(trading days?|days?|weeks?|months?|years?|times|quarters?|sessions?)\b",
                                         tl[der.end():der.end() + 14]):
            m = der
    if m is None:
        if len(cands) == 1 and re.search(r"\b(times?|rate cuts?|cuts?|hikes?|seats?|medals?|goals?|wins?|cases|deaths|"
                                         r"views|subscribers|downloads|traders|people|countries|states)\b", tl):
            m = cands[0]
        else:
            return {}
    v = _valeur(m)
    if v is None:
        return {}
    plage = re.match(r"^\s*(?:-|–|to)\s*[$€£¥]?\d+(?:\.\d+)?\s*(k|m|mn|b|bn|t|tn|thousand|millions?|billions?|trillions?)\b",
                     t[m.end():m.end() + 24], re.I)
    if plage and not m.group("ech"):
        v *= ECHELLE.get(plage.group(1).lower(), 1)        # « $20-25b » : l'échelle vaut pour les deux bornes
    avant = tl[max(0, m.start() - 30):m.start()]
    apres = tl[m.end():m.end() + 25]
    plus = "+" in t[m.start():m.end()]
    if re.search(r"\b(top|first)\s*$", avant):
        sens = "au-dessous"                              # top 10 : rang ≤ 10
    elif re.search(rf"{BAS}{REMPLISSAGE}\s*[$€£¥]?\s*$", avant) or re.match(r"^\s*(or less|or lower|or fewer)", apres):
        sens = "au-dessous"
    elif re.search(r"\b(between|exactly)\b", avant) or re.match(r"^\s*(-|–|to|and)\s*[$€£¥]?\d", apres):
        sens = "egal_ou_intervalle"
    elif plus or re.search(rf"{HAUT}{REMPLISSAGE}\s*[$€£¥]?\s*$", avant) or \
            re.match(r"^\s*(\+|or more|or higher|or greater|or above|plus)", apres):
        sens = "au-dessus"
    elif re.search(r"\bby\s*$", avant) and unite_bp(m) and not plus:
        sens = "egal_ou_intervalle"                      # « decrease rates by 25 bps » : exactement (convention)
    elif re.search(r"\b(drop\w*|fall\w*|declin\w*|decreas\w*|ris\w*|increas\w*|grow\w*|gain\w*|lose|loses|los\w*|"
                   r"reduc\w*|cut\w*)\s+by\s+(more than\s+|over\s+|at least\s+)?$", avant):
        sens = "au-dessus"                               # « drop by 30% » : l'ampleur du mouvement (convention)
    elif re.search(r"\b(times?|rate cuts?|cuts?|hikes?)\b", apres):
        sens = "egal_ou_intervalle"                      # « 3 rate cuts » : exactement N (forme des marchés)
    else:
        sens = None
    u = (m.group("apres") or "").lower()
    if u in ("%", "percent", "per cent"):
        unite = "pourcentage"
    elif u in ("bps", "basis points", "bp"):
        unite = "points_de_base"
    elif m.group("avant") or re.match(r"^\s*(dollars?|euros?|usd|eur)\b", apres) or \
            re.search(r"\b(price|prices|settle\w*|sale|sold for|sells? for|crude|oil|wti|brent|share price|stock price)\b", tl):
        unite = "monnaie"                                # reprise : prix d'actif écrit sans signe
    else:
        unite = "nombre"
    out = {"seuil": v, "unite": unite}
    if sens:
        out["sens"] = sens
    return out
