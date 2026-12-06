"""Section « Briques » de la page de recherche (2026-12-06, 13 h 12, accord de l'auteur).

L'automatisation et les agents plafonnent sur le jugement de pertinence : l'auteur cherche lui-même des sources sur le
web, catégorie par catégorie, et les propose sur la page ; un passage quotidien les vérifie (propositions_auteur dans
decouverte_sources). Ce module calcule chaque nuit les catégories et leur couverture par notre index :
1. FAMILLES de questions (mots de recherche_question.MOTS_FAMILLE), avec le nombre de sources de leur brique.
2. THÈMES de la carte des écosystèmes (compartiments des fiches ecosystemes/*.yaml) : mots-clés = nom du compartiment,
   termes et acteurs rattachés sur la carte (lecteur-local, docs/donnees.json) ; mécanismes déjà notés sur la carte
   (éléments « mécanisme : … ») ; statut de couverture de la carte (« à trouver »…) ; articles de l'index sur 60 jours.
3. ENTITÉS de la carte (lecteur-local, docs/entites.json) : angle mort signalé par l'auteur (la carte est trop
   généraliste). Les plus importantes (chefs d'État et de gouvernement, banques centrales, organisations, groupes
   armés, entreprises, entités cocitées) que notre index cite au plus SEUIL_ANGLE_MORT fois en 60 jours.
ForecastBench viendra élargir les familles quand son archivage existera (piste 6). Sans modèle, sans réseau.
    uv run python briques_categories.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import recherche_index as ri

FICHIER = ri.INDEX.parent / "briques-categories.json"
FENETRE = 60
SEUIL_ANGLE_MORT = 2
MAX_ENTITES_EXAMINEES = 9000
QUOTAS = {"dirigeant": 180, "entreprise": 120, "organisation": 100}
POIDS_SORTE = {"banque centrale": 2.5, "organisation internationale": 2.5, "groupe armé": 2.5, "institution": 2.0,
               "alliance": 2.0, "cartel": 2.0, "union": 2.0, "entreprise": 1.0, "personne": 1.0, "dirigeant public": 0.5}


def compter(c, termes: list[str], depuis: str) -> int:
    """Articles de l'espace « actualité » depuis cette date dont le titre (ou sa traduction) contient l'un des termes."""
    termes = [t.replace('"', " ").strip() for t in termes if t and t.strip()][:10]
    if not termes:
        return 0
    expr = "{titre titre_fr} : (" + " OR ".join(f'"{t}"' for t in termes) + ")"
    genres = ri.ESPACES["actualite"]
    try:
        return c.execute("SELECT COUNT(*) FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts MATCH ? "
                         f"AND d.genre IN ({','.join('?' * len(genres))}) AND d.date >= ?",
                         (expr, *genres, depuis)).fetchone()[0]
    except Exception:
        return 0


def familles(carnet: dict | None = None) -> list[dict]:
    import recherche_nuages as rn
    import recherche_question as rq
    out = []
    for f, mots in rq.MOTS_FAMILLE.items():
        out.append({"id": f"famille:{f}", "type": "famille", "nom": rn.LIBELLES.get(f, f.replace("_", " ")),
                    "mots": mots.split()[:14], "sources_brique": len((carnet or {}).get(f"famille:{f}") or [])})
    return out


def _court(x) -> str:
    return re.sub(r"\s+", " ", str(x or "")).strip()


def themes(c, dossier: Path, donnees: dict, depuis: str) -> list[dict]:
    import yaml
    termes: dict[str, list[str]] = {}
    for t in donnees.get("termes") or []:
        if "étiquette seule" in str(t.get("note") or ""):
            continue
        for r in t.get("rattachement") or []:
            termes.setdefault(r, []).append(t["terme"])
    for t in donnees.get("acteurs_termes") or []:
        termes.setdefault(t.get("compartiment") or "", []).append(t["terme"])
    statut = {n["id"]: (n.get("couverture") or {}).get("statut") for n in donnees.get("noeuds") or []
              if n.get("sorte") == "compartiment"}
    out = []
    for f in sorted(dossier.glob("*.yaml")):
        try:
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get("theme"):
            continue
        for x in d.get("compartiments") or []:
            if not isinstance(x, dict) or not x.get("id"):
                continue
            ident = f"{d['theme']}:{x['id']}"
            elements = x.get("elements") or []
            if isinstance(elements, str):
                elements = [elements]
            mecas = [re.sub(r"^\s*m[ée]canismes?\s*:\s*", "", _court(e), flags=re.I) for e in elements
                     if re.match(r"^\s*m[ée]canismes?\s*:", _court(e), re.I)]
            mots = list(dict.fromkeys(termes.get(ident, [])))[:12]
            if not mots:                         # pas de terme rattaché : morceaux courts du nom (« AIEA », « ASEAN »)
                mots = [m.strip() for m in re.split(r"[,;()—–]| et | and ", _court(x.get("nom")))
                        if 2 <= len(m.strip()) and len(m.split()) <= 3][:6]
            out.append({"id": f"theme:{ident}", "type": "theme", "nom": _court(x.get("nom")), "fiche": _court(d.get("nom")),
                        "mots": mots, "mecanismes": [m[:300] for m in mecas[:3]],
                        "statut_carte": statut.get(ident) or "", "articles_60j": compter(c, mots, depuis) if mots else 0})
    # les moins couvertes d'abord : « à trouver » sur la carte, puis le moins d'articles
    out.sort(key=lambda t: (t["statut_carte"] != "a_trouver", t["articles_60j"], t["nom"]))
    return out


def variantes(nom: str) -> list[str]:
    """Formes sous lesquelles la presse cite une personne : nom complet, deux derniers mots (« Cyril Ramaphosa »),
    dernier mot de 6 lettres ou plus, peu ambigu (« Macron », « Dissanayake »)."""
    m = nom.split()
    out = [nom]
    if len(m) >= 3:
        out.append(" ".join(m[-2:]))
    if len(m) >= 2 and len(m[-1]) >= 6:
        out.append(m[-1])
    return list(dict.fromkeys(out))


def importance(e: dict, cocites: set) -> float:
    p = 3.0 if e.get("chef") else POIDS_SORTE.get(e.get("sorte") or "", 0.5)
    return round(p + (1.0 if e.get("id") in cocites else 0.0) + 0.2 * len(e.get("comps") or []), 2)


def groupe(e: dict) -> str:
    s = e.get("sorte") or ""
    return "dirigeant" if s == "dirigeant public" else "entreprise" if s in ("entreprise", "personne") else "organisation"


def entites(c, ents: dict, noms_themes: dict, depuis: str) -> tuple[list[dict], int]:
    """Entités peu citées par notre index, les plus importantes d'abord, avec un quota par groupe (sinon les seuls
    chefs d'État et de gouvernement rempliraient la liste)."""
    cocites = {x.get("a") for x in ents.get("cocites") or []} | {x.get("b") for x in ents.get("cocites") or []}
    liste = sorted(ents.get("entites") or [], key=lambda e: -importance(e, cocites))[:MAX_ENTITES_EXAMINEES]
    out, pris = [], {g: 0 for g in QUOTAS}
    for e in liste:
        nom, g = _court(e.get("nom")), groupe(e)
        if len(nom) < 3 or pris[g] >= QUOTAS[g]:
            continue
        n = compter(c, variantes(nom), depuis)
        if n > SEUIL_ANGLE_MORT:
            continue
        pris[g] += 1
        org = _court(e.get("poste") if e.get("sorte") == "entreprise" else e.get("org"))
        out.append({"id": f"entite:{e.get('id')}", "type": "entite", "groupe": g, "nom": nom, "sorte": e.get("sorte") or "",
                    "pays": e.get("pays") or [], "poste": _court(e.get("poste"))[:120], "org": org[:80],
                    "mots": variantes(nom) + ([org] if e.get("sorte") == "entreprise" and org else []),
                    "themes": [noms_themes.get(t, t) for t in (e.get("comps") or [])[:3]],
                    "importance": importance(e, cocites), "articles_60j": n})
        if all(pris[k] >= QUOTAS[k] for k in QUOTAS):
            break
    return out, len(liste)


def calculer(c, dossier: Path, donnees: dict, ents: dict, carnet: dict | None = None,
             aujourdhui: date | None = None) -> dict:
    auj = aujourdhui or datetime.now(timezone.utc).date()
    depuis = (auj - timedelta(days=FENETRE)).isoformat()
    th = themes(c, dossier, donnees, depuis)
    en, examinees = entites(c, ents, {t["id"].removeprefix("theme:"): t["nom"] for t in th}, depuis)
    return {"date": auj.isoformat(), "fenetre_jours": FENETRE, "familles": familles(carnet), "themes": th,
            "entites": en, "entites_examinees": examinees, "seuil_angle_mort": SEUIL_ANGLE_MORT}


def _lire(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def principal() -> int:
    import recherche_briques as rbq
    lect = Path("lecteur") / "docs"
    if not lect.exists():
        lect = Path("../lecteur-local/docs")
    r = calculer(ri.ouvrir(), Path("ecosystemes"), _lire(lect / "donnees.json", {}), _lire(lect / "entites.json", {}),
                 rbq.charger())
    FICHIER.parent.mkdir(parents=True, exist_ok=True)
    FICHIER.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"date": r["date"], "familles": len(r["familles"]), "themes": len(r["themes"]),
                      "themes_a_trouver": sum(t["statut_carte"] == "a_trouver" for t in r["themes"]),
                      "themes_sans_article": sum(t["articles_60j"] == 0 for t in r["themes"]),
                      "entites_angle_mort": len(r["entites"]), "entites_examinees": r["entites_examinees"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
