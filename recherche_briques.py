"""Briques de recherche (2026-12-06, 9 h 13, accord de l'auteur ; affichage choisi : une seule liste, étiquette « ciblée »).

Chaque recherche regarde D'ABORD les sources jugées pertinentes pour les termes tapés (la « brique » de ces termes),
PUIS tout l'index. Les résultats des sources ciblées passent en tête et portent l'étiquette « ciblée » ; les autres
suivent, sans doublon. Un terme sans brique : recherche large seule, comme avant.

Le carnet des briques (briques.json, privé, hors dépôt) est recalculé chaque nuit. Pour chaque terme (un mot, en
minuscules sans accents) et chaque famille de question (« famille:marche »…), une liste de sources classées par score.
Trois indices, le plus fort compte :
1. THÈMES DU FLUX (carte) : un flux branché sur la fiche « Ukraine » entre dans la brique « ukraine » (score 0,5).
   Un thème porté par trop de sources (plus de MAX_THEME) ne cible rien : ignoré.
2. NOTES DE L'AUTEUR : pour un terme, une source dont les articles ont reçu au moins 2 « oui » et dont la part de
   « oui » lissée atteint SEUIL_NOTES entre dans la brique (score = cette part). Une source souvent jugée inutile pour ce
   terme (au moins 3 notes, 20 % de « oui » ou moins) en est EXCLUE, même si son thème l'y mettait.
3. SOURCES AJOUTÉES depuis « Sources proposées » : liées aux noms de la question qui les a fait trouver (score 0,6).
Garde-fous : MAX_PAR_BRIQUE sources au plus par brique ; le créneau d'exploration du mode question reste en place.
Chaque note garde le bloc d'où vient le résultat (ciblée ou large), pour la mesure prévue dans
preenregistrements/briques-ciblees.md.
    uv run python recherche_briques.py        # le passage de la nuit
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import recherche_index as ri

DOSSIER = ri.INDEX.parent
CARNET = DOSSIER / "briques.json"
SCORE_THEME, SCORE_AJOUTEE, SCORE_AUTEUR = 0.5, 0.6, 0.8
A_PRIORI, POIDS = 0.35, 5
SEUIL_NOTES = 0.5
MAX_THEME, MAX_PAR_BRIQUE = 12, 15
VIDES = set("les des une un le la de du et ou en au aux pour par sur dans avec sans est sont the and for with from "
            "that this will what who how are was were has have not but its into over under after before than more "
            "less new news".split())


def cles_texte(texte: str) -> list[str]:
    """Termes d'une requête : mots de 3 lettres ou plus, en minuscules sans accents, mots vides retirés."""
    texte = re.sub(r"[^\w]+", " ", texte or "")          # « Russie–Ukraine » (tiret long) : deux mots, pas un
    return sorted({w for w in ri._plat(texte) if len(w) > 2 and w not in VIDES and not w.isdigit()})


def cles_question(question: str, _cache: dict = {}) -> list[str]:
    """Termes d'une question Metaculus : ses noms (objets) et sa famille."""
    if question not in _cache:
        import recherche_question as rq
        try:
            dec = rq.decouper(question)
            _cache[question] = sorted(set(cles_texte(" ".join(dec["objets"]))) | {f"famille:{f}" for f in dec["familles"]})
        except Exception:
            _cache[question] = cles_texte(question)
    return _cache[question]


def calculer(c, notes: dict, ajoutees: list[dict] | None = None) -> dict:
    """notes : {(requête normée, lien): ligne de jugement} (recherche_boucle.lire) → carnet des briques."""
    briques: dict[str, dict[str, dict]] = defaultdict(dict)

    def poser(cle, source, score, raison):
        if not cle or not source:
            return
        x = briques[cle].setdefault(source, {"score": 0.0, "raisons": []})
        x["score"] = max(x["score"], round(score, 3))
        if raison not in x["raisons"]:
            x["raisons"].append(raison)

    # 1. thèmes des flux
    par_mot: dict[str, set] = defaultdict(set)
    for source, themes in c.execute("SELECT DISTINCT source, themes FROM docs WHERE COALESCE(themes, '') != '' "
                                    "AND genre = 'flux'"):
        for etiquette in str(themes).split(","):
            for w in cles_texte(etiquette):
                par_mot[w].add(source)
    for w, sources in par_mot.items():
        if len(sources) <= MAX_THEME:
            for s in sources:
                poser(w, s, SCORE_THEME, "thème du flux")
    # 2. notes de l'auteur
    compte: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    sources_lien: dict[str, str] = {}
    for (_, lien), d in notes.items():
        if lien not in sources_lien:
            r = c.execute("SELECT source FROM docs WHERE lien = ?", (lien,)).fetchone()
            sources_lien[lien] = (r[0] if r else "") or ""
        s = sources_lien[lien]
        if not s:
            continue
        cles = cles_question(d.get("q") or "") if d.get("mode") == "question" else cles_texte(d.get("q") or "")
        for k in cles:
            compte[(k, s)][0] += int(d["note"])
            compte[(k, s)][1] += 1
    exclues = set()
    for (k, s), (oui, n) in compte.items():
        lisse = (oui + A_PRIORI * POIDS) / (n + POIDS)
        if n >= 3 and oui / n <= 0.2:
            exclues.add((k, s))
        elif oui >= 2 and lisse >= SEUIL_NOTES:
            poser(k, s, lisse, f"tes notes ({oui} oui sur {n})")
    # 3. sources ajoutées depuis la page
    for a in ajoutees or []:
        for k in cles_question(a.get("question") or ""):
            poser(k, a.get("domaine"), SCORE_AJOUTEE, "source ajoutée pour une question")
        # 2026-12-06 : sources proposées à la main par l'auteur depuis une carte de la section « Briques »
        cat = str(a.get("categorie") or "")
        cles = set(cles_texte(" ".join(a.get("mots") or []))) | ({cat} if cat.startswith("famille:") else set())
        for k in cles:
            poser(k, a.get("domaine"), SCORE_AUTEUR, "source trouvée par l'auteur pour cette catégorie")
    termes = {}
    for k, sources in briques.items():
        liste = [{"source": s, **v} for s, v in sources.items() if (k, s) not in exclues]
        liste.sort(key=lambda x: (-x["score"], x["source"]))
        if liste:
            termes[k] = liste[:MAX_PAR_BRIQUE]
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "termes": termes,
            "exclusions": len(exclues)}


_lu: dict = {}


def charger(fichier: Path | None = None) -> dict:
    """Carnet des briques, relu seulement s'il a changé ; vide s'il n'existe pas encore."""
    fichier = fichier or CARNET
    try:
        m = fichier.stat().st_mtime
    except OSError:
        return {}
    if _lu.get("f") != (fichier, m):
        try:
            _lu["c"] = json.loads(fichier.read_text(encoding="utf-8")).get("termes") or {}
        except (OSError, ValueError):
            _lu["c"] = {}
        _lu["f"] = (fichier, m)
    return _lu["c"]


def sources_ciblees(carnet: dict, cles: list[str]) -> dict[str, list[str]]:
    """source → termes dont la brique la contient."""
    out: dict[str, list[str]] = defaultdict(list)
    for k in cles:
        for x in carnet.get(k) or []:
            out[x["source"]].append(k.replace("famille:", "famille "))
    return dict(out)


def marquer(res: list[dict], cibles: dict[str, list[str]]) -> list[dict]:
    """Pose « ciblee » (et les termes de la brique) sur chaque résultat ; rend la liste."""
    for r in res:
        termes = cibles.get(r.get("source") or "")
        r["ciblee"] = bool(termes)
        if termes:
            r["brique"] = termes[:3]
    return res


def cibler(res: list[dict], carnet: dict, cles: list[str]) -> list[dict]:
    """Recherche en deux temps sur une liste déjà triée : sources ciblées d'abord, puis le reste, chacun dans son
    ordre ; les articles marqués « bruit » restent à la fin."""
    marquer(res, sources_ciblees(carnet, cles))
    bruit = [r for r in res if "bruit" in (r.get("signaux") or [])]
    propres = [r for r in res if "bruit" not in (r.get("signaux") or [])]
    return [r for r in propres if r["ciblee"]] + [r for r in propres if not r["ciblee"]] + bruit


def principal() -> int:
    import recherche_boucle as rb
    c = ri.ouvrir()
    notes, _ = rb.lire()
    try:
        ajoutees = json.loads((DOSSIER / "sources-ajoutees.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ajoutees = []
    carnet = calculer(c, notes, ajoutees)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    CARNET.write_text(json.dumps(carnet, ensure_ascii=False, indent=1), encoding="utf-8")
    t = carnet["termes"]
    print(json.dumps({"date": carnet["date"], "briques": len(t), "familles": sum(k.startswith("famille:") for k in t),
                      "sources_moyennes": round(sum(len(v) for v in t.values()) / max(1, len(t)), 1),
                      "exclusions": carnet["exclusions"]}, ensure_ascii=False))   # chiffres seulement (vie privée)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
