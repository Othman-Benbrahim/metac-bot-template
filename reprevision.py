"""Reprévision dès qu'une annonce sort : briques 2 à 4 du plan (claude/plan-reprevision-sur-annonce-2026-12-05.md).

Plan validé par l'auteur le 2026-12-05 (« let's go ») ; le 2026-12-13 à 6 h 26 : « On ne le fait pas en ombre, on
l'applique ». Brique 1 (acteurs et sources qui trancheront) : acteurs_questions.py, registre/questions-acteurs.jsonl.

Chaque jour, pour chaque question du tournoi et du minibench déjà prévue, ouverte aux prévisions et encore ouverte :
- brique 2 : deux recherches Keenable (termes + acteur ; titre de la question), titres et liens seulement ;
- brique 3 : tri par le code (publié après notre dernière prévision et dans les 3 derniers jours, titre qui cite un
  acteur noté ou au moins deux mots de la question), puis un petit modèle (relais des modèles gratuits) répond « ce
  fait change-t-il ce qui décidera la question ? » par oui ou non et une phrase ; jamais une probabilité ;
- brique 4 : un « oui » entre dans registre/a-reprevoir.jsonl ; le bot reprévoit la question au passage suivant
  (alphabet_bot._reprevoir), avec le fait nouveau en tête de sa recherche.
Garde-fous du plan : au plus 5 reprévisions par jour ; au plus une par question tous les 3 jours ; jamais pour un fait
antérieur à la dernière prévision ; aucune cote ni prévision de foule.
    uv run python -u reprevision.py
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REG = Path("registre")
ACTEURS = REG / "questions-acteurs.jsonl"
JOURNAL = REG / "journal-bot.jsonl"
FILE = REG / "a-reprevoir.jsonl"
VUS = REG / "reprevision-vus.json"
BILAN = REG / "reprevision.json"
MAX_PAR_JOUR = 5
ECART_JOURS = 3
FENETRE_JOURS = 3
MAX_JUGES = 30
FOULE = ("polymarket", "manifold", "kalshi", "metaculus", "predictit", "forecastbench")
VIDES = {"will", "the", "of", "in", "on", "by", "before", "after", "and", "or", "a", "an", "to", "for", "be", "is", "at",
         "with", "from", "than", "more", "less", "least", "most", "any", "its", "their", "this", "that", "2026", "2027",
         "december", "january", "november", "between", "over", "under", "above", "below", "per", "new"}
GENERIQUES = {"international", "administration", "security", "national", "commission", "department", "agency", "office",
              "organization", "organisation", "ministry", "federal", "council", "bank", "government", "united", "states",
              "association", "institute", "corporation", "company", "group", "authority", "service", "services",
              "committee", "court", "house", "board", "foundation", "inc.", "ltd", "party", "nations", "union"}


def _jsonl(p: Path) -> list[dict]:
    out = []
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def derniere_prevision(journal: Path = JOURNAL) -> dict[str, dict]:
    """Dernière prévision publiée de chaque question (hors essais) : {question_id: ligne}."""
    out = {}
    for x in _jsonl(journal):
        if x.get("mode") == "test_questions" or str(x.get("publie")).lower() == "false" or x.get("p_poste") in (None, ""):
            continue
        out[str(x.get("question_id"))] = x
    return out


def mots(t: str) -> set[str]:
    return {m for m in re.findall(r"[a-z0-9][a-z0-9'\-]{2,}", (t or "").lower()) if m not in VIDES}


def noms_acteurs(acteurs: list[str]) -> set[str]:
    """Formes reconnaissables d'un acteur : sigle entre parenthèses, mots de 4 lettres ou plus."""
    out = set()
    for a in acteurs or []:
        out |= {s.lower() for s in re.findall(r"\(([A-Za-z0-9&.\-]{2,})\)", a)}
        out |= {m for m in mots(re.sub(r"\(.*?\)", " ", a)) if len(m) >= 4 and m not in GENERIQUES}
    return out


def pertinent(titre_fait: str, q: dict) -> bool:
    m = mots(titre_fait)
    return bool(m & noms_acteurs(q.get("acteurs"))) or len(m & mots(q.get("titre", ""))) >= 2


def sans_foule_ni_verdict(titre: str) -> bool:
    """Le titre ne cite ni cote, ni prévision de foule, ni verdict (mêmes filtres que la recherche du bot)."""
    try:
        import alphabet_recherche as ar_
        return not ar_.sans_foule(titre)[1] and not ar_.sans_verdict(titre)[1]
    except Exception:
        return True


def ids_ouverts() -> set[str] | None:
    """Questions ouvertes aux prévisions (tournoi et minibench), au sens du journal (question, sinon page) ; None si
    la liste est indisponible (on garde alors le seul contrôle de la date de résolution)."""
    try:
        from forecasting_tools import MetaculusClient
        c = MetaculusClient()
        out = set()
        for cible in (c.CURRENT_AI_COMPETITION_ID, c.CURRENT_MINIBENCH_ID):
            for q in c.get_all_open_questions_from_tournament(cible):
                out.add(str(getattr(q, "id_of_question", None) or getattr(q, "id_of_post", "")))
        return out
    except Exception:
        return None


def candidats(q: dict, depuis: str, jour: str, chercher) -> list[dict]:
    """Résultats Keenable publiés après `depuis` (dernière prévision, exclue) et dans la fenêtre, pertinents."""
    bas = max(depuis, (date.fromisoformat(jour) - timedelta(days=FENETRE_JOURS)).isoformat())
    lendemain = (date.fromisoformat(jour) + timedelta(days=1)).isoformat()
    req = [q.get("titre", "")]
    if q.get("termes"):
        req.insert(0, " ".join([q["termes"][0]] + (q.get("acteurs") or [])[:1]))
    out, vus = [], set()
    for r in req:
        for x in (chercher(r, lendemain) or {}).get("resultats") or []:
            u, p = x.get("url") or "", (x.get("publie") or "")[:10]
            if not u or u in vus or any(f in (x.get("domaine") or "") for f in FOULE):
                continue
            vus.add(u)
            if p and bas < p <= jour and pertinent(x.get("titre", ""), q) and sans_foule_ni_verdict(x.get("titre", "")):
                out.append({"titre": x.get("titre", "")[:200], "url": u, "domaine": x.get("domaine", ""), "publie": p})
    return out


def consigne(q: dict, fait: dict) -> list[dict]:
    return [{"role": "system", "content": "You check whether a news item changes what will settle a forecasting "
                                          "question. Never give a probability. Answer with a JSON object only."},
            {"role": "user", "content":
                f"Question: {q.get('titre', '')}\nResolution date: {q.get('fin', '')}\n"
                f"Actors who will settle it: {', '.join(q.get('acteurs') or [])}\n"
                f"News item ({fait['publie']}, {fait['domaine']}): {fait['titre']}\n\n"
                "Does this news item change what will decide the question (a new decision, announcement, completed "
                "step, cancellation, or schedule change), compared with the situation before it was published? "
                'Return {"change": "oui" or "non", "phrase": "one sentence quoting what changes, or empty"}'}]


def _oui(d: dict) -> bool:
    v = d.get("change")
    return v is True or str(v or "").strip().lower().startswith(("oui", "yes", "true"))


def _ecrire(L: dict) -> None:
    with FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(L, ensure_ascii=False) + "\n")


def principal(jour: str | None = None, chercher=None, demander=None, ouverts=...) -> dict:
    jour = jour or datetime.now(timezone.utc).date().isoformat()
    if chercher is None:
        import keenable
        chercher = keenable.chercher
    cpt = None
    if demander is None:
        import decouverte_ia as dia
        cpt = dia.Compteur()
        demander = lambda m: dia.demander(m, cpt)               # noqa: E731
    if ouverts is ...:
        ouverts = ids_ouverts()
    der = derniere_prevision()
    file = [x for x in _jsonl(FILE) if x.get("question_id") and x.get("date")]
    vus = json.loads(VUS.read_text(encoding="utf-8")) if VUS.exists() else {}
    n_jour = sum(1 for x in file if x["date"] == jour)
    recents = {}
    for x in file:
        recents[str(x["question_id"])] = max(recents.get(str(x["question_id"]), ""), x["date"])
    questions = {}
    for q in _jsonl(ACTEURS):                                   # la dernière ligne par question l'emporte
        questions[str(q.get("question_id"))] = q
    bilan = {"date": jour, "questions": 0, "candidats": 0, "juges": 0, "oui": 0, "en_file": 0, "refus": {},
             "liste_ouverte": ouverts is not None, "ouvertes_metaculus": len(ouverts) if ouverts is not None else None}
    juges = 0

    def refus(r):
        bilan["refus"][r] = bilan["refus"].get(r, 0) + 1

    def sauver():
        VUS.write_text(json.dumps(vus, ensure_ascii=False, indent=1), encoding="utf-8")
    for qid, q in sorted(questions.items()):
        if n_jour >= MAX_PAR_JOUR:
            refus("plafond de 5 par jour")
            break
        x = der.get(qid)
        if not x:
            refus("aucune prévision publiée")
            continue
        if str(q.get("fin") or "9999")[:10] < jour:
            refus("échéance passée")
            continue
        if ouverts is not None and qid not in ouverts:
            refus("fermée aux prévisions")
            continue
        depuis = str(x.get("date_information") or "")[:10]
        try:
            dernier = max([depuis] + ([recents[qid]] if qid in recents else []))
            if (date.fromisoformat(jour) - date.fromisoformat(dernier)).days < ECART_JOURS:
                refus("moins de 3 jours depuis la dernière prévision ou reprévision")
                continue
        except ValueError:
            refus("date de prévision illisible")
            continue
        bilan["questions"] += 1
        C = [c for c in candidats(q, depuis, jour, chercher) if c["url"] not in vus.get(qid, [])]
        bilan["candidats"] += len(C)
        for c in C[:3]:
            if juges >= MAX_JUGES:
                refus("plafond de jugements")
                break
            juges += 1
            d = demander(consigne(q, c))
            if not isinstance(d, dict):
                refus("aucune réponse du modèle")              # le lien n'est pas marqué vu : rejugé plus tard
                continue
            vus.setdefault(qid, []).append(c["url"])
            if _oui(d):
                bilan["oui"] += 1
                L = {"date": jour, "question_id": qid, "url_question": q.get("url") or x.get("url"),
                     "mode": x.get("mode"), "titre": q.get("titre"), "fait": c["titre"], "source": c["url"],
                     "domaine": c["domaine"], "publie": c["publie"], "phrase": str(d.get("phrase") or "")[:300],
                     "derniere_prevision": depuis}
                _ecrire(L)
                n_jour += 1
                bilan["en_file"] += 1
                recents[qid] = jour
                break
        sauver()
    bilan["juges"] = juges
    bilan["appels_modele"] = getattr(cpt, "appels", juges)
    sauver()
    BILAN.write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    return bilan


# ---------- lu par le bot ----------
_CACHE: dict = {}


def a_reprevoir(jour: str | None = None, reg: Path = REG) -> dict[str, dict]:
    """Questions de la file encore à reprévoir : entrée de moins de 3 jours, et aucune prévision publiée depuis (la
    reprévision faite, la dernière prévision est datée du jour de l'entrée ou après). Clé : le numéro de la question
    tel que le journal l'écrit (question, sinon page) ; jamais le numéro de page, qui peut coïncider avec le numéro
    d'une autre question (relecture du 13/12). Gardé en mémoire 60 s (lu par le relais pour chaque question)."""
    import time
    jour = jour or datetime.now(timezone.utc).date().isoformat()
    k = (jour, str(reg))
    if k in _CACHE and time.monotonic() - _CACHE[k][0] < 60:
        return _CACHE[k][1]
    der = derniere_prevision(reg / "journal-bot.jsonl")
    out = {}
    for L in _jsonl(reg / "a-reprevoir.jsonl"):
        try:
            if (date.fromisoformat(jour) - date.fromisoformat(L["date"])).days >= ECART_JOURS:
                continue
            qid = str(L["question_id"])
        except (KeyError, ValueError, TypeError):
            continue
        x = der.get(qid)
        if x and str(x.get("date_information") or "")[:10] >= L["date"]:
            continue
        out[qid] = L
    _CACHE[k] = (time.monotonic(), out)
    return out


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
