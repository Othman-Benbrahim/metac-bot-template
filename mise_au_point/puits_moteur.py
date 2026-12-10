"""Essai « le puits dans le moteur » (préenregistrement : preenregistrements/puits-moteur.md, commit 84578b32, écrit
avant ce code). Sur le serveur, en une tâche :

    uv run python -u mise_au_point/puits_moteur.py banc

1. copie l'index et le fichier de vecteurs (l'index en service n'est pas touché) ;
2. verse dans la copie les articles du puits du 2026-11-26 au 2026-12-10 (lien, titre, date, site, noms ; genre « puits ») ;
3. calcule les vecteurs de leurs titres dans la copie des vecteurs ;
4. C (index actuel) contre CP (copie avec le puits) sur les 60 questions du banc 1, juge à l'aveugle, un seul passage ;
5. écrit registre/puits-moteur.json, puis efface les copies (le verdict dira s'il faut verser le puits en service).
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

import recherche_hybride as rh  # noqa: E402
import recherche_index as ri  # noqa: E402

DEBUT, FIN = date(2026, 11, 26), date(2026, 12, 10)
GENRES_C = ("flux", "brief", "")
GENRES_CP = ("flux", "brief", "", "puits")
TOP = 5
SORTIE = ICI / "registre" / "puits-moteur.json"


def copier(source: Path, dest: Path) -> sqlite3.Connection:
    """Copie cohérente d'une base SQLite (API de sauvegarde), même pendant une écriture."""
    if dest.exists():
        dest.unlink()
    s = sqlite3.connect(source)
    d = sqlite3.connect(dest)
    s.backup(d)
    s.close()
    return d


def docs_puits(lignes: list[dict]) -> list[dict]:
    out = []
    for r in lignes:
        out.append({"lien": r.get("u"), "titre": r.get("t"), "date": r.get("j"), "source": r.get("d", ""),
                    "genre": "puits", "mots": " ".join(r.get("n") or [])})
    return out


def verser(c, docs: list[dict]) -> int:
    """Ajoute à la copie ; titre_fr = '' (jamais traduit) ; un lien déjà présent garde sa ligne."""
    n = ri.ajouter(c, docs)
    c.execute("UPDATE docs SET titre_fr = '' WHERE genre = 'puits' AND titre_fr IS NULL")
    c.commit()
    return n


def fenetre(c, q: dict, genres) -> dict:
    import banc_recherche_hybride as b
    fin = min(b.echeance(q), FIN.isoformat())
    return rh.candidats(c, DEBUT.isoformat(), fin, genres)


def versions(c, cp, v, vp, q: dict, plongeur) -> tuple[dict, dict]:
    fen_c, fen_p = fenetre(c, q, GENRES_C), fenetre(cp, q, GENRES_CP)
    top = {"C": rh.rrf([rh.lexical(c, q["question"], fen_c), rh.sens(v, q["question"], fen_c, plongeur)]),
           "CP": rh.rrf([rh.lexical(cp, q["question"], fen_p), rh.sens(vp, q["question"], fen_p, plongeur)])}
    return top, {**fen_p, **fen_c}


def utiles(x: dict, v: str) -> int:
    return sum(x["jugements"].get(l, False) for l in x["top"][v][:TOP])


def criteres(par_q: list[dict]) -> dict:
    import banc_recherche_hybride as b
    garde = b.JUGEES
    try:
        b.JUGEES = ["C", "CP"]
        m = b.mesures(par_q)
    finally:
        b.JUGEES = garde
    e = b.ecart(par_q, "CP", "C")
    gagnees = [x["id"] for x in par_q if utiles(x, "C") == 0 and utiles(x, "CP") > 0]
    perdues = [x["id"] for x in par_q if utiles(x, "C") > 0 and utiles(x, "CP") == 0]
    c1, c2, c3 = e["gagne"], len(gagnees) >= 5, len(perdues) <= 2
    return {"mesures": m, "CP_contre_C": e, "questions_gagnees": gagnees, "questions_perdues": perdues,
            "critere_1": c1, "critere_2": c2, "critere_3": c3, "verdict_puits_en_service": bool(c1 and c2 and c3)}


def banc(c, cp, v, vp, plongeur, questions, juger, compteur) -> dict:
    rng = random.Random(20261210)
    par_q, sans_juge = [], 0
    for i, q in enumerate(questions, 1):
        top, fen = versions(c, cp, v, vp, q, plongeur)
        union = sorted({l for k in top for l in top[k][:TOP]})
        rng.shuffle(union)
        ids = {str(j + 1): l for j, l in enumerate(union)}
        j = juger(q, [(k, fen[l][0], fen[l][2]) for k, l in ids.items()], compteur)
        if j is None:
            sans_juge += 1
            continue
        par_q.append({"id": q["id"], "question": q["question"], "top": {k: top[k][:TOP] for k in top},
                      "jugements": {ids[k]: u for k, u in j.items() if k in ids},
                      "titres": {l: fen[l][0] for l in union}, "genres": {l: fen[l][3] for l in union},
                      "fenetre": {"C": len(fenetre(c, q, GENRES_C)), "CP": len(fenetre(cp, q, GENRES_CP))}})
        print(f"{i}/{len(questions)} jugée ({len(union)} titres)", flush=True)
    res = {"preenregistrement": "preenregistrements/puits-moteur.md", "date": date.today().isoformat(),
           "fenetre": [DEBUT.isoformat(), FIN.isoformat()], "questions_jugees": len(par_q), "sans_juge": sans_juge}
    if par_q:
        res.update(criteres(par_q))
        res["questions_sans_rien_dans_la_fenetre"] = sum(1 for x in par_q if not x["top"]["C"] and not x["top"]["CP"])
    res["detail"] = par_q
    return res


def principal() -> int:
    import banc_recherche_hybride as b
    import decouverte_ia as dia
    import preselection
    import puits
    if SORTIE.exists():
        print("banc déjà passé (un seul passage) :", SORTIE)
        return 1
    dossier = ri.INDEX.parent
    c = ri.ouvrir()
    v = rh.ouvrir_vecteurs()
    plongeur = preselection.plongeur_fastembed()
    print("vecteurs de l'index actuel ajoutés :", rh.calculer_vecteurs(c, v, plongeur, depuis=DEBUT.isoformat()), flush=True)
    copie_i, copie_v = dossier / "index-puits-essai.sqlite", dossier / "vecteurs-puits-essai.sqlite"
    try:
        cp = copier(ri.INDEX, copie_i)
        # les vecteurs du puits déjà calculés lors d'un passage interrompu avant tout jugement sont gardés (50 min)
        vp = sqlite3.connect(copie_v) if copie_v.exists() else copier(rh.VECTEURS, copie_v)
        lignes = puits.charger(DEBUT, FIN)
        n = verser(cp, docs_puits(lignes))
        print(f"puits : {len(lignes)} lignes lues, {n} documents nouveaux dans la copie", flush=True)
        print("vecteurs du puits :", rh.calculer_vecteurs(cp, vp, plongeur, depuis=DEBUT.isoformat()), flush=True)
        dia.MAX_APPELS = max(dia.MAX_APPELS, 2 * b.N_QUESTIONS)
        compteur = dia.Compteur()
        res = banc(c, cp, v, vp, plongeur, b.questions(), lambda q, docs, k: b.juger(q, docs, k), compteur)
        res.update({"puits_lignes": len(lignes), "puits_nouveaux": n, "modeles": dict(compteur.modeles),
                    "appels": compteur.appels, "jetons": [compteur.entree, compteur.sortie]})
        SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: res.get(k) for k in ("questions_jugees", "sans_juge", "puits_nouveaux", "mesures",
                                                  "CP_contre_C", "questions_gagnees", "questions_perdues", "critere_1",
                                                  "critere_2", "critere_3", "verdict_puits_en_service",
                                                  "questions_sans_rien_dans_la_fenetre", "modeles")},
                         ensure_ascii=False))
    finally:
        copie_i.unlink(missing_ok=True)
        if SORTIE.exists():
            copie_v.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["banc"]:
        print(__doc__)
        sys.exit(2)
    sys.exit(principal())
