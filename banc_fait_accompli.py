"""Banc du fait accompli et des jalons datés (preenregistrements/fait-accompli-et-jalons.md, validé par l'auteur le
2026-12-18 à 5 h 04). Hors Metaculus : questions oui/non de Manifold « Will … by/before <date> ? ».

Chaque jour, pour les questions créées depuis le 2026-11-28 et pas encore scellées : les 20 titres du puits
d'actualité publiés au plus tard le jour de prévision (création + 1 jour) ; le modèle local (Qwen3 4B) cherche
(1) un titre qui dit que l'événement a déjà eu lieu, (2) les étapes obligatoires qui restent et leur délai minimal
(cité dans un titre ou pris dans la table fixe des délais). Le code vérifie tout ; le relecteur (Gemma 3 4B, autre
famille) confirme la citation du fait accompli. Les deux sorties sont scellées, déclenchées ou non. Puis relevé des
issues (oui / non seulement, jamais la cote) et mesure quand 30 déclenchements de chaque règle sont réunis (ou le
31/03/2027 : non conclue). Écrit registre/banc-fait-accompli/ (titres de questions publiques, citations courtes de
titres d'articles, nos sorties, l'issue ; aucun texte d'article).
    uv run python banc_fait_accompli.py           # passage du jour
    uv run python banc_fait_accompli.py mesure    # verdicts préenregistrés
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import questions_externes as qe

DOSSIER = Path("registre") / "banc-fait-accompli"
PREV, RES = DOSSIER / "previsions.jsonl", DOSSIER / "resolutions.jsonl"
TABLE = Path("donnees") / "delais-minimaux.json"
EMPREINTE_TABLE = DOSSIER / "table-delais.sha256"
DEBUT, MAX_PAR_JOUR, MAX_ISSUES = "2026-11-28", 25, 80
# amendement du 2026-12-18 (validé par l'auteur, avant tout calcul) : collecte jusqu'au 31/03/2027, passe unique au
# plus tard le 30/06/2027, et un déclenchement ne compte que si l'échéance écrite dans le titre est passée
N_MIN, FIN_COLLECTE, FIN_MESURE = 30, "2027-03-31", "2027-06-30"
MARCHE = "https://api.manifold.markets/v0/market/"

_MOIS_RE = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
_MOIS_ABR = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\.?"
# relecture du 18/12 : « by » suivi d'une date (pas « by the House »)
_AVANT = re.compile(r"\b(by|before)\s+(?:the\s+)?(?:end\s+of\s+|eoy\s*|start\s+of\s+)?(?:q[1-4]\s+)?(?:"
                    r"\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+" + _MOIS_RE + r"|" + _MOIS_RE + r"\b|"
                    + _MOIS_ABR + r"\s+\d|eoy\b|20\d{2}\b)", re.I)
_PASSE = re.compile(r"\b(signed|passed|approved|announced|launched|released|confirmed|appointed|elected|won(?!')|"
                    r"resigned|died|killed|arrested|convicted|sentenced|ratified|enacted|adopted|completed|reached|"
                    r"agreed|declared|invaded|struck|captured|unveiled|published|filed|named|sworn in|took office|"
                    r"has been|have been|was|were|became)\b", re.I)
_PAS_FAIT = re.compile(r"\b(will|would|could|may|might|plans?|planned|planning|expected|expects|set to|to be|"
                       r"poised|aims?|considering|weighs?|mulls?|proposed|proposes|threatens?|vows?|seeks?|"
                       r"should|if|whether|rumou?r|reportedly|denies|denied|no|not|never|fails?|failed|"
                       r"rejects?|rejected|delay|delays|delayed|postpone[sd]?|blocked|blocks|vetoe?d?|vetoes|"
                       r"cancel+ed|cancels?|halted|halts?|stalled|stalls?|suspended|suspends?|scrapped|withdrawn)\b"
                       r"|n't\b|\?", re.I)
VIDES = {"will", "the", "and", "before", "after", "with", "from", "that", "this", "than", "into", "over", "least",
         "more", "most", "there", "their", "which", "what", "when", "year", "years", "end", "eoy"}


def _jsonl(f: Path) -> list[dict]:
    out = []
    for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def _mots(s: str) -> set[str]:
    """Mots pleins : ni mots vides, ni années, ni mois (relecture du 18/12 : « 2027 » ne prouve pas le sujet)."""
    return {w for w in re.findall(r"[a-z0-9]{4,}", (s or "").lower())
            if w not in VIDES and not re.fullmatch(r"(19|20)\d{2}|\d+", w) and not re.fullmatch(_MOIS_RE, w)}


def table() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def empreinte_table() -> str:
    return hashlib.sha256(TABLE.read_bytes()).hexdigest()


# ---------------------------------------------------------------- questions
def est_avant(titre: str) -> bool:
    return bool(re.match(r"\s*will\b", titre or "", re.I)) and bool(_AVANT.search(titre or ""))


def candidates(externes: list[dict], deja: set[str], auj: date) -> list[dict]:
    out = []
    for q in externes:
        if q.get("plateforme") != "manifold" or q.get("categorie") != "BINARY" or q["id"] in deja:
            continue
        if not (DEBUT <= q.get("cree", "") < auj.isoformat()) or qe.bruit(q["titre"]) or not est_avant(q["titre"]):
            continue
        out.append(q)
    return out[:MAX_PAR_JOUR]


def jour_prevision(q: dict) -> date:
    return date.fromisoformat(q["cree"]) + timedelta(days=1)


# ---------------------------------------------------------------- règle 1 : le fait accompli
def consigne_fait(q: dict, titres: list[dict]) -> list[dict]:
    lignes = "\n".join(f"- [{t['j']}] {t['t']}" for t in titres)
    u = (f"Question (yes/no): {q['titre']}\n\nNews headlines published before today:\n{lignes}\n\n"
         "Does one headline state, as a fact, that the event asked by the question HAS ALREADY HAPPENED (not planned, "
         "not expected, not rumoured)? If yes, copy that headline's words exactly. Answer in JSON only: "
         '{"deja_arrive": true or false, "citation": "exact words of the headline, or empty"}')
    return [{"role": "system", "content": "You read news headlines carefully and never guess."},
            {"role": "user", "content": u}]


def verifier_fait(rep: dict | None, q: dict, titres: list[dict], jour: date) -> dict:
    """Déclenché seulement si : le modèle dit oui ; la citation est dans un titre daté au plus tard le jour de
    prévision ; ce titre est au passé accompli, sans futur ni conditionnel ; il partage au moins deux mots pleins
    avec la question."""
    r = {"declenche": False, "citation": None, "motif": None}
    if not isinstance(rep, dict) or rep.get("deja_arrive") is not True:
        r["motif"] = "non"
        return r
    c = str(rep.get("citation") or "").strip()
    t = next((x for x in titres if c and c.lower() in x["t"].lower() and x["j"] <= jour.isoformat()), None)
    if t is None:
        r["motif"] = "citation absente des titres"
        return r
    if not _PASSE.search(t["t"]) or _PAS_FAIT.search(t["t"]):
        r["motif"] = "titre pas au passé accompli"
        return r
    if len(_mots(t["t"]) & _mots(q["titre"])) < 2:
        r["motif"] = "sujet de la question absent du titre"
        return r
    return {"declenche": True, "citation": t["t"][:300], "date_titre": t["j"], "motif": None}


def consigne_relecture(q: dict, citation: str) -> list[dict]:
    return [{"role": "system", "content": "You check another model's reading. Be strict."},
            {"role": "user", "content": f"Question (yes/no): {q['titre']}\nHeadline: {citation}\n\nDoes this headline "
                                        "state that the event asked by the question has already happened, so that the "
                                        'question is (almost) certainly YES? JSON only: {"confirme": true or false}'}]


# ---------------------------------------------------------------- règle 2 : les jalons datés
def consigne_jalons(q: dict, titres: list[dict], tab: dict) -> list[dict]:
    lignes = "\n".join(f"- [{t['j']}] {t['t']}" for t in titres)
    cles = "\n".join(f"- {k}: {v['jours']} days ({v['quoi']})" for k, v in tab["delais"].items())
    u = (f"Question (yes/no): {q['titre']}\nDeadline: see the question.\n\nNews headlines published before today:\n"
         f"{lignes}\n\nKnown minimum legal delays (key: days):\n{cles}\n\n"
         "List the MANDATORY steps that have NOT happened yet and must all happen before the event can occur. For each "
         "step give its minimum delay in days, taken either from one of the known delays above (give its key) or from a "
         "headline (copy the headline's exact words). Only steps that are required by law or procedure, not guesses. "
         'JSON only: {"etapes": [{"etape": "...", "cle": "key or empty", "jours": number, "citation": "exact headline '
         'words or empty"}]}')
    return [{"role": "system", "content": "You know legal and institutional procedures and never invent delays."},
            {"role": "user", "content": u}]


_NUM_MOIS = {m: k for k, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"), start=1)}


def _fin_mois(a: int, mo: int) -> date:
    return date(a + (mo == 12), mo % 12 + 1, 1) - timedelta(days=1)


def echeance(q: dict) -> date | None:
    """Date limite écrite dans le titre (jamais la clôture Manifold, qui peut changer après une résolution précoce :
    relecture du 18/12). « by/before March 1, 2027 », « Dec 31, 2026 », « 31 January 2027 », « 12/20/26 » (années
    2026 et après), « by/before (the) end of Q1 2027 / March 2027 / 2027 » (fin de la période), « before Q2 2027 /
    March 2027 / 2027 » (veille du début), « by Q2 2027 / March 2027 / 2027 » (fin). Sinon None."""
    t = q.get("titre") or ""
    mois = {**_NUM_MOIS, **{m[:3]: k for m, k in _NUM_MOIS.items()}, "sept": 9}

    def num(m_):
        return mois.get(m_.lower().rstrip(".")[:4] if m_.lower().startswith("sept") else m_.lower().rstrip(".")[:3])
    m = re.search(r"\b(?:by|before)\s+(?:the\s+)?(" + _MOIS_RE + r"|" + _MOIS_ABR + r")\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})",
                  t, re.I)
    if m and num(m.group(1)):
        try:
            return date(int(m.group(3)), num(m.group(1)), int(m.group(2)))
        except ValueError:
            return None
    m = re.search(r"\b(?:by|before)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(" + _MOIS_RE + r")\s+(20\d{2})", t, re.I)
    if m:
        try:
            return date(int(m.group(3)), _NUM_MOIS[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            return None
    m = re.search(r"\b(?:by|before)\s+(?:the\s+)?(\d{1,2})/(\d{1,2})/(\d{2,4})\b", t, re.I)
    if m:
        a = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
        if a < 2026:
            return None
        try:
            return date(a, int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None
    m = re.search(r"\b(by|before)\s+(?:the\s+)?(end\s+of\s+)?q([1-4])\s+(20\d{2})", t, re.I)
    if m:
        k, a = int(m.group(3)), int(m.group(4))
        if m.group(1).lower() == "before" and not m.group(2):
            return date(a, 3 * k - 2, 1) - timedelta(days=1)
        return _fin_mois(a, 3 * k)
    m = re.search(r"\b(by|before)\s+(?:the\s+)?(end\s+of\s+)?(" + _MOIS_RE + r")\s+(20\d{2})", t, re.I)
    if m:
        a, mo = int(m.group(4)), _NUM_MOIS[m.group(3).lower()]
        if m.group(1).lower() == "before" and not m.group(2):
            return date(a, mo, 1) - timedelta(days=1)
        return _fin_mois(a, mo)
    m = re.search(r"\b(by|before)\s+(?:the\s+)?(end\s+of\s+|eoy\s*)?(20\d{2})\b", t, re.I)
    if m:
        a = int(m.group(3))
        return date(a - 1, 12, 31) if (m.group(1).lower() == "before" and not m.group(2)) else date(a, 12, 31)
    return None


def verifier_jalons(rep: dict | None, q: dict, titres: list[dict], tab: dict, jour: date) -> dict:
    """Somme des délais minimaux des étapes vérifiées (clé de la table, ou délai chiffré présent dans un titre cité) ;
    déclenché si la somme dépasse le nombre de jours restants avant l'échéance."""
    fin = echeance(q)
    r = {"declenche": False, "somme_jours": 0, "jours_restants": (fin - jour).days if fin else None,
         "etapes": [], "motif": None}
    if fin is None:
        r["motif"] = "échéance illisible"
        return r
    if not isinstance(rep, dict) or not isinstance(rep.get("etapes"), list):
        r["motif"] = "réponse illisible"
        return r
    vues = set()
    tq = (q.get("titre") or "").lower()
    for e in rep["etapes"][:8]:
        if not isinstance(e, dict):
            continue
        cle = str(e.get("cle") or "").strip()
        if cle in tab["delais"]:
            # une clé ne compte qu'une fois, et seulement si la question nomme son pays (relecture du 18/12)
            if cle in vues or not any(re.search(r"\b" + re.escape(m) + r"\b", tq) for m in tab["delais"][cle]["mots"]):
                continue
            vues.add(cle)
            r["etapes"].append({"etape": str(e.get("etape") or "")[:120], "cle": cle,
                                "jours": int(tab["delais"][cle]["jours"])})
            continue
        c = str(e.get("citation") or "").strip()
        try:
            j = int(float(e.get("jours")))
        except (TypeError, ValueError, OverflowError):
            continue
        t = next((x for x in titres if c and c.lower() in x["t"].lower() and x["j"] <= jour.isoformat()), None)
        # délai cité tel quel, en jours (« 30 days »), 1 à 365, pas une année ; une citation ne sert qu'une fois
        deja_cles = {x["jours"] for x in r["etapes"] if x.get("cle")}
        if (t is None or not (1 <= j <= 365) or c.lower() in vues or j in deja_cles
                or not re.search(r"(?<![\d.])" + str(j) + r"[- ]days?\b", c, re.I)):
            continue                                       # (même délai qu'une clé déjà comptée : même étape)
        vues.add(c.lower())
        r["etapes"].append({"etape": str(e.get("etape") or "")[:120], "citation": t["t"][:300], "jours": j})
    r["somme_jours"] = sum(e["jours"] for e in r["etapes"])
    r["declenche"] = bool(r["etapes"]) and r["somme_jours"] > r["jours_restants"]
    return r


# ---------------------------------------------------------------- passage du jour
def prevoir(auj: date, demander=None, compteur=None, relire=None, chercher=None) -> dict:
    import contextlib
    if auj.isoformat() > FIN_COLLECTE:
        return {"fini": "collecte close (31/03/2027)"}
    DOSSIER.mkdir(parents=True, exist_ok=True)
    emp = empreinte_table()
    if not EMPREINTE_TABLE.exists():
        EMPREINTE_TABLE.write_text(emp + "\n", encoding="utf-8")      # contrôle 3 : table fixée au premier passage
    elif EMPREINTE_TABLE.read_text(encoding="utf-8").strip() != emp:
        return {"erreur": "table des délais modifiée après le premier passage (contrôle 3) : rien scellé"}
    tab = table()
    deja = {x["id"] for x in _jsonl(PREV)}
    C = candidates(qe.lire(), deja, auj)
    if chercher is None:
        import puits
        chercher = puits.chercher
    n, viol1, sans_reponse = 0, 0, 0
    try:
        pile = contextlib.ExitStack()
        if demander is None:
            import modeles_locaux as ml
            import questions_possibles as qp
            demander, compteur = qp.demander_local("ecrivain")
            relire, compteur_r = qp.demander_local("relecteur")
            if C:
                pile.enter_context(ml.Serveur("ecrivain"))
                pile.enter_context(ml.Serveur("relecteur"))
        else:
            compteur_r = compteur
        with pile, PREV.open("a", encoding="utf-8", buffering=1) as f:
            for q in C:
                jour = jour_prevision(q)
                titres = [{"j": t["j"], "t": t["t"]} for t in chercher(q["titre"], jusqu=jour, jours=30, limite=20)]
                base = {"id": q["id"], "titre": q["titre"], "cree": q["cree"], "jour_prevision": jour.isoformat(),
                        "scelle": auj.isoformat(), "titres_lus": len(titres), "table_sha256": emp}
                if any(t["j"] > jour.isoformat() for t in titres):           # contrôle 1 : exclue, scellée comme telle
                    viol1 += 1
                    f.write(json.dumps({**base, "exclue": "contrôle 1"}, ensure_ascii=False) + "\n")
                    continue
                for c_ in (compteur, compteur_r):
                    if c_ is not None:
                        c_.appels = 0
                r1 = demander(consigne_fait(q, titres), compteur) if titres else {"deja_arrive": False}
                r2 = demander(consigne_jalons(q, titres, tab), compteur)
                if r1 is None or r2 is None:
                    sans_reponse += 1                     # pas scellée : reprise au passage suivant (mêmes titres)
                    if _tentative(q["id"]) >= MAX_REPRISES:
                        f.write(json.dumps({**base, "exclue": "sans réponse lisible"}, ensure_ascii=False) + "\n")
                    continue
                f1 = verifier_fait(r1, q, titres, jour)
                if f1["declenche"] and relire is not None:
                    ok = relire(consigne_relecture(q, f1["citation"]), compteur_r)
                    if ok is None:
                        sans_reponse += 1
                        continue
                    if ok.get("confirme") is not True:
                        f1 = {**f1, "declenche": False, "motif": "non confirmé par le relecteur"}
                f2 = verifier_jalons(r2, q, titres, tab, jour)
                f.write(json.dumps({**base, "fait_accompli": f1, "jalons": f2}, ensure_ascii=False) + "\n")
                n += 1
    except Exception as e:                  # modèle local absent : le relevé des issues et la mesure tournent quand même
        return {"candidates": len(C), "scellees": n, "erreur": f"{type(e).__name__} {e}"[:200]}
    return {"candidates": len(C), "scellees": n, "violations_controle_1": viol1, "sans_reponse": sans_reponse}


MAX_REPRISES = 3


def _tentative(ident: str) -> int:
    """Compte les passages sans réponse lisible d'une question (registre/banc-fait-accompli/reprises.json)."""
    f = DOSSIER / "reprises.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        d = {}
    d[ident] = d.get(ident, 0) + 1
    f.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return d[ident]


def issue(marche: dict) -> int | None:
    if not marche.get("isResolved"):
        return None
    return {"YES": 1, "NO": 0}.get(str(marche.get("resolution") or "").upper())


def relever(auj: date, client=None) -> dict:
    import httpx

    import politesse
    faites = {x["id"] for x in _jsonl(RES)}
    a_voir = [x for x in _jsonl(PREV) if x["id"] not in faites and not x.get("exclue")]
    # relecture du 18/12 : échéances passées d'abord, puis les autres en tournant chaque jour (jamais bloqué en tête)
    passees = [x for x in a_voir if (echeance(x) or date.max) <= auj]
    autres = [x for x in a_voir if x not in passees]
    if autres:
        k = auj.toordinal() % len(autres)
        autres = autres[k:] + autres[:k]
    a_voir = passees + autres
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
    n = 0
    try:
        with RES.open("a", encoding="utf-8") as f:
            for x in a_voir[:MAX_ISSUES]:
                try:
                    m = qe.obtenir(client, MARCHE + x["id"], {})
                except Exception:
                    continue
                if not m.get("isResolved"):
                    continue
                f.write(json.dumps({"id": x["id"], "issue": issue(m), "releve": auj.isoformat()}) + "\n")
                n += 1
    finally:
        if own:
            client.close()
    return {"a_voir": len(a_voir), "relevees": n}


# ---------------------------------------------------------------- mesure
def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def mesurer(prev: list[dict], res: list[dict], auj: date) -> dict:
    """Passe unique (préenregistrement) : le verdict n'est calculé qu'une fois, quand LES DEUX règles ont chacune au
    moins 30 déclenchements résolus À ÉCHÉANCE PASSÉE (amendement du 18/12 : sur Manifold un OUI arrive dès
    l'événement, un NON seulement à l'échéance), ou après le 30/06/2027 ; avant, seulement les effectifs."""
    issues = {r["id"]: r["issue"] for r in res if r.get("issue") in (0, 1)}
    P = [x for x in prev if x["id"] in issues and not x.get("exclue") and (echeance(x) or date.max) <= auj]
    D = {regle: [x for x in P if (x.get(regle) or {}).get("declenche")] for regle in ("fait_accompli", "jalons")}
    out = {"resolues": len(P), "declenchements_resolus": {k: len(v) for k, v in D.items()}}
    pret = all(len(v) >= N_MIN for v in D.values())
    if not pret and auj.isoformat() <= FIN_MESURE:
        out["pret"] = False
        return out
    for regle, cle, test in (("fait_accompli", "regle_1", lambda lo, hi, p: p >= 0.95 and lo >= 0.90),
                             ("jalons", "regle_2", lambda lo, hi, p: p <= 0.10 and hi <= 0.15)):
        n = len(D[regle])
        k = sum(issues[x["id"]] for x in D[regle])
        if n >= N_MIN:
            lo, hi = wilson(k, n)
            out[cle] = {"n": n, "oui": k, "part_oui": round(k / n, 4), "wilson_95": [round(lo, 4), round(hi, 4)],
                        "verdict": "critère atteint" if test(lo, hi, k / n) else "critère non atteint"}
        else:
            out[cle] = {"n": n, "oui": k, "verdict": "non conclue (moins de 30 déclenchements au 30/06/2027)"}
    out["passe_unique"] = auj.isoformat()
    return out


def principal(argv: list[str]) -> int:
    auj = datetime.now(timezone.utc).date()
    if argv[1:2] == ["mesure"]:
        f = DOSSIER / "mesure.json"
        ancien = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        if ancien.get("passe_unique"):
            r = ancien                                     # verdict figé : jamais recalculé
        else:
            r = mesurer(_jsonl(PREV), _jsonl(RES), auj)
            DOSSIER.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        r = {"prevoir": prevoir(auj), "relever": relever(auj)}
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
