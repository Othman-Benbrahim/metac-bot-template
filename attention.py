"""Pics d'attention (piste 3 des « six pistes », décision de l'auteur du 2026-12-05 ; lancement validé le 2026-12-06, 20 h 06).

Quand un sujet du calendrier des décisions (registre des moments) ou de la carte (entités et thèmes des Briques) monte
soudain dans l'actualité de nos sources, une question a plus de chances d'arriver : on veut le voir AVANT.

Mesure de l'attention : articles de l'espace « actualité » de l'index (flux de la carte, briefs, lettres) dont le titre
ou sa traduction contient un mot du sujet, jour par jour sur 17 jours. Un pic : au moins 3 articles sur les 3 derniers
jours, et un rythme au moins double de celui des 14 jours d'avant (plancher d'un article tous les 14 jours, pour qu'un
sujet jamais vu ne fasse pas un rapport infini). Sans modèle ; sans cote ni prévision de foule.
Pas encore branchés : pages vues de Wikipédia et GDELT (même interface, plus tard).

Écrit ~/alphabet/recherche/attention.json (serveur ; contient les titres de quelques articles de l'index, comme la page de
recherche) ; servi par GET /api/attention.
    uv run python attention.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import calendrier_echeances as ce
import recherche_index as ri

SORTIE = ri.INDEX.parent / "attention.json"
CATEGORIES = ri.INDEX.parent / "briques-categories.json"
JOURS_RECENTS, JOURS_AVANT = 3, 14
MIN_RECENTS, RAPPORT_MIN = 3, 2.0


def mots_moment(m: dict) -> list[str]:
    """Mots cherchés pour un moment : pour une élection, les mots distinctifs du nom (pays, adjectif), comme la règle
    calendrier_echeances.correspond ; sinon les mots-clés du moment."""
    mots = [x for x in (m.get("mots") or "").split("/") if x.strip()]
    if m.get("famille") == "Élection":
        out = []
        for x in mots:
            out += [w for w in re.findall(r"[^\W\d_]+", x) if len(w) > 4 and w.lower() not in ce.GENERIQUES]
        return list(dict.fromkeys(out))[:6]
    return mots[:8]


def sujets(auj: date, categories: dict | None = None) -> list[dict]:
    import moments
    out = []
    for m in moments.construire(auj - timedelta(days=1), auj + timedelta(days=45)):
        mots = mots_moment(m)
        if utiles(mots):
            out.append({"id": f"moment:{m['date']}:{m['evenement'][:80]}", "type": "moment", "nom": m["evenement"],
                        "mots": mots, "date": m["date"], "famille": m["famille"], "source_resolution": m["source_resolution"],
                        "origine": m["origine"]})
    if categories is None:
        try:
            categories = json.loads(CATEGORIES.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            categories = {}
    for k in ("entites", "themes"):
        for x in categories.get(k, []):
            if utiles(x.get("mots") or []):
                out.append({"id": x["id"], "type": x.get("type", k[:-1]), "nom": x["nom"], "mots": x["mots"][:8],
                            "fiche": x.get("fiche", ""), "pays": x.get("pays", [])})
    return out


def utiles(mots: list[str]) -> list[str]:
    """Écarte les mots trop courts et génériques (« air », « eau », « sols ») : un mot seul en minuscules de 4 lettres
    ou moins. Les sigles (ECB, Fed, AIEA) et les expressions sont gardés."""
    return [t for t in mots if t and t.strip() and not (" " not in t.strip() and len(t.strip()) <= 4 and t.strip().islower())]


def volume(c, depuis: str) -> Counter:
    genres = ri.ESPACES["actualite"]
    return Counter({d: n for d, n in c.execute(
        f"SELECT substr(date, 1, 10), COUNT(*) FROM docs WHERE genre IN ({','.join('?' * len(genres))}) AND date >= ? "
        "GROUP BY 1", (*genres, depuis)).fetchall()})


def dates_articles(c, mots: list[str], depuis: str) -> list[tuple[str, str, str]]:
    termes = [t.replace('"', " ").strip() for t in utiles(mots)][:10]
    if not termes:
        return []
    expr = "{titre titre_fr} : (" + " OR ".join(f'"{t}"' for t in termes) + ")"
    genres = ri.ESPACES["actualite"]
    try:
        return c.execute("SELECT d.date, d.titre, d.lien FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid "
                         f"WHERE docs_fts MATCH ? AND d.genre IN ({','.join('?' * len(genres))}) AND d.date >= ? "
                         "ORDER BY d.date DESC", (expr, *genres, depuis)).fetchall()
    except Exception:
        return []


def _fenetres(par_jour: Counter, auj: date) -> tuple[int, int]:
    recents = sum(par_jour[(auj - timedelta(days=i)).isoformat()] for i in range(JOURS_RECENTS))
    avant = sum(par_jour[(auj - timedelta(days=i)).isoformat()] for i in range(JOURS_RECENTS, JOURS_RECENTS + JOURS_AVANT))
    return recents, avant


def pic(par_jour: Counter, auj: date, vol: Counter | None = None) -> dict:
    """Rapport des rythmes (3 derniers jours contre 14 d'avant), divisé par le même rapport pour TOUT l'index : un index
    qui grossit (nouvelles sources) ne fait pas monter tous les sujets à la fois."""
    recents, avant = _fenetres(par_jour, auj)
    rapport = (recents / JOURS_RECENTS) / (max(avant, 1) / JOURS_AVANT)
    if vol is not None:
        vr, va = _fenetres(vol, auj)
        if vr and va:
            rapport /= (vr / JOURS_RECENTS) / (va / JOURS_AVANT)
    return {"recents": recents, "avant": avant, "rapport": round(rapport, 2),
            "pic": recents >= MIN_RECENTS and rapport >= RAPPORT_MIN}


def calculer(c, auj: date, S: list[dict]) -> dict:
    depuis = (auj - timedelta(days=JOURS_RECENTS + JOURS_AVANT)).isoformat()
    pics, suivis = [], 0
    vol = volume(c, depuis)
    for s in S:
        A = dates_articles(c, s["mots"], depuis)
        par = Counter((d or "")[:10] for d, _, _ in A)
        p = pic(par, auj, vol)
        suivis += 1
        if p["pic"]:
            pics.append({**s, **p, "articles": [{"date": d[:16], "titre": t, "lien": l} for d, t, l in A[:3]]})
    pics.sort(key=lambda x: (-x["rapport"], -x["recents"]))
    return {"date": auj.isoformat(), "calcule_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sujets_suivis": suivis, "regle": f"≥ {MIN_RECENTS} articles sur {JOURS_RECENTS} jours et rythme ≥ "
            f"{RAPPORT_MIN:g} × celui des {JOURS_AVANT} jours d'avant", "pics": pics}


def principal() -> int:
    auj = datetime.now(timezone.utc).date()
    r = calculer(ri.ouvrir(), auj, sujets(auj))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"sujets_suivis": r["sujets_suivis"], "pics": len(r["pics"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
