"""Banc du BPA trimestriel : fourchette annoncée par l'entreprise (E2) contre Foster sans annonce (E1).
Préenregistrement : preenregistrements/bpa-annonce.md (validé le 2026-12-17, 20 h 15 ; précisions techniques et
corrections de relecture écrites avant toute collecte). Mesuré sur l'historique, jamais sur Metaculus. Rien n'est
branché dans le bot.

    SEC_CONTACT_EMAIL=… OVH_AI_ENDPOINTS_ACCESS_TOKEN=… python mise_au_point/bpa_annonce.py collecter
    python mise_au_point/bpa_annonce.py banc

collecter : pour chaque entreprise de collecte_edgar.ENTREPRISES, les fins de trimestre (reportDate des 10-Q et 10-K,
API « submissions ») et les communiqués de résultats (8-K, point 2.02) déposés du 2013-01-01 au 2026-03-31. Dans chaque
communiqué, seuls les paragraphes et lignes de tableau utiles sont envoyés à gpt-oss-120b (OVH), qui rend le BPA GAAP
dilué publié et l'annonce de BPA GAAP dilué pour le trimestre suivant. Le code vérifie chaque citation, chaque chiffre
(et son signe), le mot GAAP (annonces) et l'absence de « non-GAAP » / « adjusted ». Seuls les CHIFFRES et des drapeaux
sont gardés (registre/bpa-communiques.jsonl, registre/bpa-trimestres.json) ; jamais le texte.
banc : E1 et E2, contrôles 1 à 5, critères ; écrit registre/bpa-annonce.json. Refuse de conclure si la collecte est
incomplète (lignes en échec ou coupées par le plafond de coût).
"""
from __future__ import annotations

import csv
import html
import json
import math
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
REG = ICI / "registre"
SORTIE_COLLECTE = REG / "bpa-communiques.jsonl"
SORTIE_FINS = REG / "bpa-trimestres.json"
SORTIE_BILAN = REG / "bpa-collecte-bilan.json"
SORTIE_BANC = REG / "bpa-annonce.json"
EDGAR = REG / "edgar-trimestres.csv"
DEBUT_COLLECTE, FIN_COLLECTE = "2013-01-01", "2026-03-31"
# 2026-12-18 (branchement de E2, décision de l'auteur) : la collecte hebdomadaire (collecte_bpa.yaml) prolonge la fin
# jusqu'au jour même ; le banc (passe unique déjà faite) n'est pas relancé.
FIN_COLLECTE = os.environ.get("BPA_FIN_COLLECTE") or FIN_COLLECTE
DEBUT_JUGE, FIN_JUGE = "2018-01-01", "2025-12-31"          # fins de trimestre jugées
PS = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)
MODELE = "gpt-oss-120b"
BASE = (os.environ.get("OVH_AI_ENDPOINTS_BASE") or "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1").rstrip("/")
PRIX_E, PRIX_S = 0.09 / 1e6, 0.47 / 1e6
PLAFOND_USD = 2.0
GRAINE, TIRAGES = 20261217, 2000
MOTS = re.compile(r"per share|\bEPS\b|diluted|outlook|guidance|expects?|expected|quarter", re.I)
PLAFOND_EXTRAIT = 8000                                     # caractères (coût : moins de 2 $ au total)
ECHECS = ("plafond_cout", "erreur_modele")


# ---------------------------------------------------------------- texte
def _ligne_tableau(m: re.Match) -> str:
    cellules = re.split(r"(?is)</t[dh]\s*>", m.group(1))
    vals = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in cellules]
    return "\n" + " | ".join(v for v in vals if v) + "\n"


def texte_du_html(h: str) -> list[str]:
    """Lignes de texte ; chaque ligne de tableau devient UNE ligne (cellules séparées par « | »), même quand chaque
    cellule contient des blocs (format Workiva)."""
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?is)<tr[^>]*>(.*?)</tr\s*>", _ligne_tableau, h)
    h = re.sub(r"(?i)</(p|div|li|h\d|table)\s*>|<br\s*/?>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    lignes = [re.sub(r"\s+", " ", l).strip() for l in t.split("\n")]
    return [l for l in lignes if l]


def extrait(lignes: list[str], plafond: int = PLAFOND_EXTRAIT) -> str:
    out, n = [], 0
    for l in lignes:
        if MOTS.search(l):
            out.append(l)
            n += len(l)
            if n > plafond:
                break
    return "\n".join(out)


CONSIGNE = """You read excerpts of a company's quarterly earnings press release and fill a fixed form. Company: {t}.
Filed on {jour}. The quarter just reported ends on or about {fin}; the NEXT quarter ends on or about {suivant}.
Table rows are written with cells separated by " | ".

EXCERPTS:
{texte}

Return ONE JSON object and nothing else:
{{"bpa_publie": number or null, "citation_publie": "exact words copied from the excerpts",
  "annonce": null or {{"bas": number, "haut": number, "periode": "next_quarter" or "full_year" or "other",
                      "citation": "exact words copied from the excerpts"}}}}
Rules:
- "bpa_publie": GAAP diluted earnings (or loss) per share for the quarter JUST reported (not year-to-date, not
  non-GAAP, not adjusted). A loss is negative: "$(0.12)" means -0.12.
- "annonce": the company's own outlook for GAAP diluted EPS. "bas" and "haut" are the range ends (equal for a single
  value). "periode" says what it covers. Ignore any non-GAAP, adjusted or "excluding" outlook. If there is no GAAP EPS
  outlook, "annonce" is null.
- Citations must be copied exactly (short: one sentence or one table row)."""

_TIRETS = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63\uff0d]")


def _norm(s: str) -> str:
    s = (s or "").replace("\u00ad", "").replace("\u2019", "'").replace("\u00a0", " ")
    s = _TIRETS.sub("-", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return re.sub(r"non\s*-?\s*gaap", "non-gaap", s)


def chiffre_dans(x: float, citation: str) -> bool:
    """Le chiffre (valeur absolue, 2 ou 3 décimales, avec ou sans zéro de tête) apparaît dans la citation."""
    a = abs(float(x))
    formes = {f"{a:.2f}", f"{a:.3f}", f"{a:.2f}".lstrip("0") if a < 1 else ""}
    return any(f and re.search(r"(?<![\d.])" + re.escape(f) + r"(?!\d)", citation) for f in formes)


def signe_coherent(x: float, citation: str) -> bool:
    """Le signe se lit sur CE chiffre : entre parenthèses (« $(0.12) », « (0.12) ») ou précédé d'un « - » collé
    (« -$0.12 », « $-0.12 ») = perte. Un tiret entouré d'espaces (« $0.50 - $0.54 ») n'est pas un signe ; le mot « loss »
    ailleurs dans la phrase ne compte pas. Toutes les occurrences du chiffre doivent dire la même chose."""
    a = abs(float(x))
    if a == 0:
        return True
    signes = set()
    for f in {f"{a:.2f}", f"{a:.3f}"}:
        for m in re.finditer(r"(?<![\d.])" + re.escape(f) + r"(?!\d)", citation):
            avant, apres = citation[max(0, m.start() - 8):m.start()], citation[m.end():m.end() + 6]
            parentheses = bool(re.search(r"\(\s*\$?\s*$", avant) and re.match(r"\s*(\|\s*)?\)", apres))
            # « - » collé au chiffre (« -0.12 », « -$0.12 », « $-0.12 ») et qui ne suit PAS un chiffre (« 1.30-1.34 »,
            # « $1.30-$1.34 » sont des fourchettes)
            moins = bool(re.search(r"(?:^|[^\d$.])(-\$|\$-|-)$", avant))
            signes.add(parentheses or moins)
    if len(signes) != 1:
        return False
    return (x < 0) == signes.pop()


def verifier(rep: str, texte: str) -> dict:
    """Contrôle 2 et garde-fous d'extraction. Rend les chiffres admis et les motifs de rejet ; jamais de texte."""
    m = re.search(r"\{.*\}", rep or "", re.S)
    try:
        x = json.loads(m.group(0)) if m else None
    except ValueError:
        x = None
    if not isinstance(x, dict):
        return {"lisible": False, "statut": "illisible"}
    T = _norm(texte)
    out = {"lisible": True, "statut": "ok", "bpa_publie": None, "annonce": None, "rejets": []}
    try:
        b = x.get("bpa_publie")
        c = _norm(x.get("citation_publie") or "")
        if b is not None:
            b = float(b)
            if len(c) < 8 or c not in T:
                out["rejets"].append("publie_citation_introuvable")
            elif not chiffre_dans(b, c):
                out["rejets"].append("publie_chiffre_absent")
            elif not signe_coherent(b, c):
                out["rejets"].append("publie_signe")
            elif re.search(r"non-gaap|adjusted", c):
                out["rejets"].append("publie_non_gaap")
            else:
                out["bpa_publie"] = b
    except (TypeError, ValueError):
        out["rejets"].append("publie_illisible")
    a = x.get("annonce")
    if isinstance(a, dict):
        try:
            bas, haut = float(a.get("bas")), float(a.get("haut"))
            c = _norm(a.get("citation") or "")
            if a.get("periode") != "next_quarter":
                out["rejets"].append(f"annonce_{a.get('periode')}")
            elif len(c) < 8 or c not in T:
                out["rejets"].append("annonce_citation_introuvable")
            elif not (chiffre_dans(bas, c) and chiffre_dans(haut, c)):
                out["rejets"].append("annonce_chiffre_absent")
            elif not (signe_coherent(bas, c) and signe_coherent(haut, c)):
                out["rejets"].append("annonce_signe")
            elif "gaap" not in c.replace("non-gaap", ""):
                out["rejets"].append("annonce_sans_gaap")
            elif re.search(r"non-gaap|adjusted", c):
                out["rejets"].append("annonce_non_gaap")   # phrase mixte : écartée par prudence (limite déclarée)
            else:
                out["annonce"] = {"bas": min(bas, haut), "haut": max(bas, haut)}
        except (TypeError, ValueError):
            out["rejets"].append("annonce_illisible")
    return out


# ---------------------------------------------------------------- collecte
def trimestre_publie(fins: list[str], depot: str) -> tuple[str, str] | None:
    """(fin du trimestre publié, fin du trimestre suivant) pour un communiqué déposé le jour `depot`."""
    d = date.fromisoformat(depot)
    avant = [f for f in fins if date.fromisoformat(f) < d and (d - date.fromisoformat(f)).days <= 75]
    if not avant:
        return None
    f = avant[-1]
    apres = [g for g in fins if g > f and (date.fromisoformat(g) - date.fromisoformat(f)).days >= 60]
    suivant = apres[0] if apres else (date.fromisoformat(f) + timedelta(days=91)).isoformat()
    return f, suivant


class Modele:
    def __init__(self, cle: str):
        import httpx
        self.c = httpx.Client(timeout=180, headers={"Authorization": f"Bearer {cle}"})
        self.jetons = [0, 0]
        self.verrou = threading.Lock()

    def cout(self) -> float:
        with self.verrou:
            return self.jetons[0] * PRIX_E + self.jetons[1] * PRIX_S

    def __call__(self, contenu: str) -> str:
        for essai in range(3):
            try:
                r = self.c.post(BASE + "/chat/completions", json={
                    "model": MODELE, "messages": [{"role": "user", "content": contenu}], "temperature": 0,
                    "max_tokens": 1500, "reasoning_effort": "low"})
                r.raise_for_status()
                js = r.json()
                u = js.get("usage") or {}
                with self.verrou:
                    self.jetons[0] += u.get("prompt_tokens", 0)
                    self.jetons[1] += u.get("completion_tokens", 0)
                return js["choices"][0]["message"].get("content") or ""
            except Exception:
                if essai == 2:
                    raise
                time.sleep(10 * (essai + 1))
        return ""


class Sec:
    """Accès SEC : contact dans l'en-tête, ~4 requêtes/s, reprises sur 403/429/5xx (blocage temporaire de la SEC)."""

    def __init__(self, contact: str):
        import httpx
        self.c = httpx.Client(headers={"User-Agent": f"alphabet-situationnel {contact}"}, timeout=60, follow_redirects=True)
        self.echecs = 0

    def get(self, url: str):
        for attente in (0, 15, 60, 300):
            time.sleep(max(0.25, attente))
            try:
                r = self.c.get(url)
            except Exception:
                continue
            if r.status_code == 200:
                return r
            if r.status_code not in (403, 429, 500, 502, 503, 504):
                break
        self.echecs += 1
        return None


def depots(sec: Sec, cik: int) -> tuple[list[str], list[dict]] | None:
    """(fins de trimestre des 10-Q et 10-K, communiqués 8-K point 2.02), toutes pages de l'historique ; None si la liste
    des dépôts est illisible (compté, jamais silencieux)."""
    r = sec.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if r is None:
        return None
    js = r.json()
    blocs = [js["filings"]["recent"]]
    for f in js["filings"].get("files", []):
        r = sec.get(f"https://data.sec.gov/submissions/{f['name']}")
        if r is not None:
            blocs.append(r.json())
    fins, out = set(), []
    for b in blocs:
        n = len(b.get("form", []))
        for i in range(n):
            forme, j = b["form"][i], b["filingDate"][i]
            if forme in ("10-Q", "10-K") and (b.get("reportDate") or [""] * n)[i]:
                fins.add(b["reportDate"][i])
            if forme == "8-K" and "2.02" in str(b["items"][i]) and DEBUT_COLLECTE <= j <= FIN_COLLECTE:
                out.append({"depot": j, "acc": b["accessionNumber"][i], "principal": (b.get("primaryDocument") or [""] * n)[i]})
    return sorted(fins), sorted(out, key=lambda x: x["depot"])


def piece_99(sec: Sec, cik: int, acc: str, principal: str) -> str | None:
    dossier = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}"
    r = sec.get(dossier + "/index.json")
    if r is None:
        return None
    try:
        noms = [x["name"] for x in r.json()["directory"]["item"]]
    except (ValueError, KeyError, TypeError):
        return None
    cand = [n for n in noms if re.search(r"(ex-?99|exhibit ?99|dex99|ex991)", n, re.I) and n.lower().endswith((".htm", ".html", ".txt"))]
    cand.sort(key=lambda n: (0 if re.search(r"99[-_.]?1(?!\d)", n) else 1, n))
    nom = cand[0] if cand else principal
    if not nom:
        return None
    r = sec.get(f"{dossier}/{nom}")
    return r.text if r is not None else None


def _deja_faits() -> set[str]:
    if not SORTIE_COLLECTE.exists():
        return set()
    out = set()
    for l in SORTIE_COLLECTE.read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            if x.get("statut") not in ECHECS:
                out.add(x["acc"])
    return out


def collecter() -> int:
    import collecte_edgar as ce
    import politesse
    contact = os.environ.get("SEC_CONTACT_EMAIL")
    cle = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
    if not contact or not cle:
        print("::error::SEC_CONTACT_EMAIL ou clé OVH absente : rien collecté.")
        return 1
    M, sec = Modele(cle), Sec(contact)
    for u in (ce.TICKERS, "https://data.sec.gov/submissions/CIK0000320193.json",
              "https://www.sec.gov/Archives/edgar/data/320193/index.json"):
        if not politesse.autorise(sec.c, u):
            print(f"::error::SEC : refusé par robots.txt ({u})")
            return 1
    deja = _deja_faits()
    avant = json.loads(SORTIE_BILAN.read_text(encoding="utf-8")) if SORTIE_BILAN.exists() else {}
    cout_avant = float(avant.get("cout_usd_cumule") or 0.0)
    SORTIE_BILAN.write_text(json.dumps({**avant, "termine": False}, ensure_ascii=False) + "\n", encoding="utf-8")
    r = sec.get(ce.TICKERS)
    if r is None:
        print("::error::SEC : liste des entreprises illisible")
        return 1
    carte = {v["ticker"]: int(v["cik_str"]) for v in r.json().values()}
    FINS = json.loads(SORTIE_FINS.read_text(encoding="utf-8")) if SORTIE_FINS.exists() else {}
    taches, sans_trimestre, illisibles = [], 0, []
    for t in ce.ENTREPRISES:
        if t not in carte:
            print(f"::warning::{t} : CIK introuvable")
            illisibles.append(t)
            continue
        try:
            d_ = depots(sec, carte[t])
        except (ValueError, KeyError, TypeError):
            d_ = None
        if d_ is None:
            print(f"::warning::{t} : liste des dépôts illisible")
            illisibles.append(t)
            continue
        fins, L = d_
        FINS[t] = sorted(set(FINS.get(t, [])) | set(fins))
        for x in L:
            if x["acc"] in deja:
                continue
            tp = trimestre_publie(FINS[t], x["depot"])
            if tp is None:
                sans_trimestre += 1
                continue
            try:
                h = piece_99(sec, carte[t], x["acc"], x["principal"])
            except Exception:
                h = None
            if not h:
                continue
            taches.append({"t": t, **x, "fin": tp[0], "suivant": tp[1], "texte": extrait(texte_du_html(h))})
        print(f"{t} : {len(L)} communiqués, {len(fins)} fins de trimestre", flush=True)
    SORTIE_FINS.write_text(json.dumps(FINS, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    # anciennes lignes en échec : retirées, elles sont refaites
    if SORTIE_COLLECTE.exists():
        gardees = [l for l in SORTIE_COLLECTE.read_text(encoding="utf-8").splitlines()
                   if l.strip() and json.loads(l).get("statut") not in ECHECS]
        SORTIE_COLLECTE.write_text("".join(l + "\n" for l in gardees), encoding="utf-8")

    def un(x):
        base = {k: x[k] for k in ("t", "depot", "acc", "fin", "suivant")}
        if cout_avant + M.cout() > PLAFOND_USD:
            return {**base, "statut": "plafond_cout"}
        try:
            rep = M(CONSIGNE.format(t=x["t"], jour=x["depot"], fin=x["fin"], suivant=x["suivant"], texte=x["texte"]))
        except Exception as e:
            return {**base, "statut": "erreur_modele", "erreur": type(e).__name__}
        return {**base, **verifier(rep, x["texte"])}

    n = 0
    with ThreadPoolExecutor(6) as ex, SORTIE_COLLECTE.open("a", encoding="utf-8") as f:
        for r in ex.map(un, taches):
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
            if n % 200 == 0:
                print(f"{n}/{len(taches)} extraits, coût {M.cout():.2f} $", flush=True)
    bilan = {"termine": n == len(taches), "communiques_prevus": len(taches), "communiques_traites": n,
             "cout_usd": round(M.cout(), 3), "cout_usd_cumule": round(cout_avant + M.cout(), 3), "jetons": M.jetons,
             "echecs_sec": sec.echecs, "entreprises_illisibles": illisibles, "communiques_sans_trimestre": sans_trimestre}
    SORTIE_BILAN.write_text(json.dumps(bilan, ensure_ascii=False) + "\n", encoding="utf-8")
    print("fini :", json.dumps(bilan))
    return 0


# ---------------------------------------------------------------- banc
def quantile(xs: list[float], p: float) -> float:
    s = sorted(xs)
    k = (len(s) - 1) * p
    i = int(math.floor(k))
    return s[i] if i + 1 >= len(s) else s[i] + (k - i) * (s[i + 1] - s[i])


def pinball(q: list[float], y: float) -> float:
    return sum(max(p * (y - v), (p - 1) * (y - v)) for p, v in zip(PS, q)) / len(PS)


def _jours(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _ratio_fractionnement(r: float) -> float | None:
    """Rapport communiqué / EDGAR proche d'un fractionnement d'actions (2, 3, 4, 5, 10, 20… ou l'inverse), sinon None."""
    for k in (2, 3, 4, 5, 7, 8, 10, 15, 20, 25, 40, 50):
        for v in (k, 1 / k):
            if abs(r / v - 1) <= 0.03:
                return v
    return None


def series() -> tuple[dict, dict, dict, dict]:
    """Par entreprise : trimestres publiés {fin: (dépôt, BPA, base)} et annonces {fin visée: (dépôt, bas, haut)}.
    Contrôle 4 : écart de plus de 0,02 $ avec EDGAR (s'il a ce trimestre) qui n'est PAS un fractionnement d'actions →
    trimestre exclu. Contrôle 5 : la « base » d'un trimestre = rapport communiqué / EDGAR (1 sans fractionnement) ; une
    prévision dont la fenêtre mélange deux bases est écartée (BPA d'avant et d'après un fractionnement)."""
    edgar = {}
    for r in csv.DictReader(EDGAR.open(encoding="utf-8")):
        if r["mesure"] == "bpa_dilue":
            edgar[(r["entreprise"], r["fin"])] = float(r["valeur"])
    P, A = {}, {}
    ctl4 = {"compares": 0, "exclus": 0, "fractionnements": 0}
    etat = {"lignes": 0, "echecs": 0, "illisibles": 0}
    for l in SORTIE_COLLECTE.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        etat["lignes"] += 1
        if x.get("statut") in ECHECS:
            etat["echecs"] += 1
            continue
        if not x.get("lisible"):
            etat["illisibles"] += 1
            continue
        t = x["t"]
        if x.get("bpa_publie") is not None:
            y, base = x["bpa_publie"], None
            e = edgar.get((t, x["fin"]))
            if e is not None:
                ctl4["compares"] += 1
                if abs(e - y) > 0.02:
                    v = _ratio_fractionnement(y / e) if e not in (0, 0.0) else None
                    if v is None:
                        ctl4["exclus"] += 1
                        continue
                    ctl4["fractionnements"] += 1
                    base = v
                else:
                    base = 1.0
            if x["fin"] not in P.setdefault(t, {}) or x["depot"] < P[t][x["fin"]][0]:
                P[t][x["fin"]] = (x["depot"], y, base)          # premier chiffre publié
        if x.get("annonce"):
            cible = x["suivant"]
            if cible not in A.setdefault(t, {}) or x["depot"] < A[t][cible][0]:
                A[t][cible] = (x["depot"], x["annonce"]["bas"], x["annonce"]["haut"])   # annonce d'origine
    return P, A, ctl4, etat


def _lag(fins: list[str], fin: str, jours: tuple[int, int]) -> str | None:
    """Fin de trimestre située entre jours[0] et jours[1] jours avant `fin`."""
    c = [f for f in fins if jours[0] <= _jours(f, fin) <= jours[1]]
    return c[-1] if c else None


def banc() -> dict:
    P, A, ctl4, etat = series()
    bilan = json.loads(SORTIE_BILAN.read_text(encoding="utf-8")) if SORTIE_BILAN.exists() else {}
    incomplet = etat["echecs"] > 0 or not bilan.get("termine")
    lignes = []
    viol1, ecart5 = 0, 0
    echelles = {t: sorted(abs(v[1]) for v in P[t].values()) for t in P}

    def med(t, avant):
        xs = sorted(abs(P[t][f][1]) for f in P[t] if P[t][f][0] < avant)
        return xs[len(xs) // 2] if xs else None

    # écarts annoncés (publié − milieu), normalisés par l'échelle de l'entreprise connue avant l'annonce (repli commun)
    residus_tous = []
    for t in P:
        for fin, (d_ann, bas, haut) in A.get(t, {}).items():
            if fin in P[t]:
                s = med(t, d_ann)
                if s:
                    residus_tous.append((P[t][fin][0], (P[t][fin][1] - (bas + haut) / 2) / s))
    for t in sorted(P):
        fins = sorted(P[t])
        for fin in fins:
            if not (DEBUT_JUGE <= fin <= FIN_JUGE):
                continue
            d_pub, y, b_y = P[t][fin]
            l1 = _lag(fins, fin, (80, 100))
            l4 = _lag(fins, fin, (350, 380))
            l5 = _lag(fins, fin, (440, 475))
            if not (l1 and l4 and l5):
                continue
            jour_prev = P[t][l1][0]                      # prévision faite au dépôt du trimestre précédent
            # écarts g(s) − g(s−1) disponibles parmi les 20 derniers trimestres (s ≤ l1)
            eps, utilises = [], {l1, l4, l5}
            for s in [f for f in fins if 0 <= _jours(f, l1) <= 20 * 92]:
                s1, s4, s5 = _lag(fins, s, (80, 100)), _lag(fins, s, (350, 380)), _lag(fins, s, (440, 475))
                if s1 and s4 and s5:
                    eps.append((P[t][s][1] - P[t][s4][1]) - (P[t][s1][1] - P[t][s5][1]))
                    utilises |= {s, s1, s4, s5}
            eps = eps[-20:]
            if len(eps) < 12:
                continue
            bases = {P[t][f][2] for f in utilises | {fin} if P[t][f][2] is not None}
            if len(bases) > 1:
                ecart5 += 1                                 # contrôle 5 : fractionnement dans la fenêtre
                continue
            dates = [P[t][f][0] for f in utilises]
            centre1 = P[t][l4][1] + (P[t][l1][1] - P[t][l5][1])
            q1 = [centre1 + quantile(eps, p) for p in PS]
            echelle = med(t, jour_prev)
            if not echelle:
                continue
            L = {"t": t, "fin": fin, "y": y, "q1": q1, "echelle": echelle}
            if fin in A.get(t, {}):
                d_ann, bas, haut = A[t][fin]
                if d_ann <= jour_prev < d_pub:
                    b_cible = next(iter(bases), None)
                    propres = [(P[t][f][1] - (A[t][f][1] + A[t][f][2]) / 2) for f in fins
                               if f in A.get(t, {}) and P[t][f][0] < d_ann
                               and (P[t][f][2] is None or b_cible is None or P[t][f][2] == b_cible)]
                    dates += [P[t][f][0] for f in fins if f in A.get(t, {}) and P[t][f][0] < d_ann] + [d_ann]
                    if len(propres) >= 8:
                        res, propre = propres, True
                    else:
                        res, propre = [r * echelle for d, r in residus_tous if d < d_ann], False
                        dates += [d for d, r in residus_tous if d < d_ann]
                    if len(res) >= 8:
                        c2 = (bas + haut) / 2
                        L["q2"] = [c2 + quantile(res, p) for p in PS]
                        L["residus_propres"] = propre
            if max(dates) > jour_prev or jour_prev >= d_pub:  # contrôle 1 : aucune donnée postérieure
                viol1 += 1
                continue
            lignes.append(L)
    cov80 = sum(L["q1"][0] <= L["y"] <= L["q1"][5] for L in lignes) / max(1, len(lignes))
    cov60 = sum(L["q1"][1] <= L["y"] <= L["q1"][4] for L in lignes) / max(1, len(lignes))
    crit1 = 0.75 <= cov80 <= 0.85 and 0.55 <= cov60 <= 0.65
    paires = [L for L in lignes if "q2" in L]               # contrôle 3 : E1 et E2 jugés sur les mêmes trimestres
    par_ent: dict[str, list[float]] = {}
    for L in paires:
        d = (pinball(L["q2"], L["y"]) - pinball(L["q1"], L["y"])) / L["echelle"]
        par_ent.setdefault(L["t"], []).append(d)
    ents = sorted(par_ent)
    delta = sum(sum(v) for v in par_ent.values()) / max(1, len(paires))
    rng = random.Random(GRAINE)
    boot = []
    for _ in range(TIRAGES):
        tir = [rng.choice(ents) for _ in ents] if ents else []
        n = sum(len(par_ent[e]) for e in tir)
        boot.append(sum(sum(par_ent[e]) for e in tir) / n if n else 0.0)
    boot.sort()
    ic = [boot[int(0.025 * TIRAGES)], boot[int(0.975 * TIRAGES) - 1]] if ents else [None, None]
    crit2 = bool(ents) and ic[1] < 0
    cov80_2 = sum(L["q2"][0] <= L["y"] <= L["q2"][5] for L in paires) / max(1, len(paires))
    ctl3 = all(L["t"] == L["t"] and "q1" in L and "q2" in L for L in paires) and \
        len({(L["t"], L["fin"]) for L in paires}) == len(paires)
    rej: dict[str, int] = {}
    for l in SORTIE_COLLECTE.read_text(encoding="utf-8").splitlines():
        if l.strip():
            for r in json.loads(l).get("rejets", []):
                rej[r] = rej.get(r, 0) + 1
    valide = not incomplet and viol1 == 0 and ctl3
    res = {"preenregistrement": "preenregistrements/bpa-annonce.md", "collecte": {**etat, "bilan": bilan},
           "controles": {"1_aucune_donnee_future": {"violations": viol1, "passe": viol1 == 0},
                         "2_annonces_verifiees": {"rejets_extraction": rej},
                         "3_memes_trimestres": {"paires": len(paires), "passe": ctl3},
                         "4_ecart_edgar": ctl4,
                         "5_fractionnements": {"previsions_ecartees": ecart5,
                                               "note": "prudent : les trimestres de l'année qui précède un fractionnement "
                                                       "(retraités par EDGAR) sont vus comme une autre base"}},
           "E1": {"trimestres": len(lignes), "entreprises": len({L["t"] for L in lignes}), "couverture_80": round(cov80, 4),
                  "couverture_60": round(cov60, 4), "critere_1": crit1},
           "E2": {"paires": len(paires), "entreprises": len(ents),
                  "avec_residus_propres": sum(1 for L in paires if L.get("residus_propres")),
                  "delta_pinball_normalise": round(delta, 5),
                  "ic95": [None if v is None else round(v, 5) for v in ic], "critere_2": crit2,
                  "couverture_80_E2": round(cov80_2, 4)}}
    if not valide:
        res["verdict"] = ("PASSE NON VALIDE : " + ("collecte incomplète ou non terminée ; " if incomplet else "") +
                          ("contrôle 1 en défaut ; " if viol1 else "") + ("contrôle 3 en défaut" if not ctl3 else "")).strip(" ;")
    else:
        res["verdict"] = {"E1_secours": "oui" if crit1 else "non", "E2_remplace_E1": "oui" if crit2 else "non"}
    SORTIE_BANC.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "banc"
    if mode == "collecter":
        sys.exit(collecter())
    banc()
