"""Banc de la recherche hybride (préenregistrement : preenregistrements/recherche-hybride.md, commit d2bf3ce8, écrit
avant ce code). Un seul passage, sur le serveur (index et vecteurs y sont) :
    uv run python banc_recherche_hybride.py
Écrit registre/banc-recherche-hybride.json (comptes, verdicts, titres et liens des résultats jugés : ce sont des titres
d'articles publics de l'index et des questions ForecastBench CC BY-SA ; aucune donnée privée, aucune cote).
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import recherche_hybride as rh
import recherche_index as ri

SORTIE = Path("registre") / "banc-recherche-hybride.json"
JEUX = ["2026-11-22", "2026-12-06"]
SOURCES = {"polymarket", "kalshi"}
N_QUESTIONS, GRAINE, TIRAGES, TOP = 60, 20261207, 2000, 5
FENETRE_JOURS = 60
VERSIONS = ["Q", "A", "B", "L", "C", "D"]
JUGEES = ["Q", "A", "B", "C", "D"]


def questions(dossier: Path = Path("registre/forecastbench")) -> list[dict]:
    vus, out = set(), []
    for j in JEUX:
        f = dossier / f"questions-{j}.jsonl.gz"
        for l in gzip.open(f, "rt", encoding="utf-8"):
            q = json.loads(l)
            t = (q.get("question") or "").strip()
            if q.get("source") in SOURCES and t and t.lower() not in vus:
                vus.add(t.lower())
                out.append({"id": f"{q['source']}:{q['id']}", "question": t, "jeu": j,
                            "fin": (q.get("resolution_dates") or [None])[-1] or q.get("market_info_close_datetime")})
    random.Random(GRAINE).shuffle(out)
    return out[:N_QUESTIONS]


def echeance(q: dict) -> str:
    f = q.get("fin")
    return str(f)[:10] if f else "9999"


def versions(c, v, q: dict, auj: date, plongeur, chercher_q, noter=None) -> dict[str, list[str]]:
    depuis = (auj - timedelta(days=FENETRE_JOURS)).isoformat()
    fen = rh.candidats(c, depuis, echeance(q))
    out = {}
    out["Q"] = [x["lien"] for x in chercher_q(c, q["question"])["resultats"] if not x.get("exploration")
                and x["lien"] in fen][:50]
    out["A"] = [x["lien"] for x in ri.chercher(c, q["question"], 200) if x["lien"] in fen][:50]
    out["B"] = rh.sens(v, q["question"], fen, plongeur)
    out["L"] = rh.lexical(c, q["question"], fen)
    out["C"] = rh.rrf([out["L"], out["B"]])
    out["D"] = rh.reclasser(q["question"], out["C"], fen, noter) if out["C"] else []
    return out, fen


REGLES = ("Tu juges des résultats de recherche pour un prévisionniste. Pour chaque titre d'article, réponds si cet "
          "article aide à prévoir ou à trancher la question posée (information sur l'événement, ses acteurs, son "
          "calendrier ou ses causes directes). Un article seulement voisin du sujet ne compte pas. Réponds uniquement par "
          "un objet JSON.")


def juger(q: dict, docs: list[tuple[str, str, str]], compteur, appel=None) -> dict[str, bool] | None:
    """docs : (identifiant, titre, source), déjà mélangés. {identifiant: utile} ou None si aucune IA n'a répondu."""
    import decouverte_ia as dia
    if not docs:
        return {}
    lignes = "\n".join(f"{i}. [{s}] {t}" for i, t, s in docs)
    texte = (f"Question : {q['question']}\n\nArticles :\n{lignes}\n\n"
             'Format : {"jugements": [{"id": "numéro", "utile": true ou false}]}')
    d = dia.demander([{"role": "system", "content": REGLES}, {"role": "user", "content": texte}], compteur, appel)
    if not d:
        return None
    return {str(x.get("id")): bool(x.get("utile")) for x in d.get("jugements", []) if isinstance(x, dict)}


def mesures(par_q: list[dict]) -> dict:
    res = {}
    for v in JUGEES:
        p = [sum(x["jugements"].get(l, False) for l in x["top"][v][:TOP]) / TOP for x in par_q]
        s = [float(any(x["jugements"].get(l, False) for l in x["top"][v][:TOP])) for x in par_q]
        res[v] = {"precision5": round(sum(p) / len(p), 4), "succes5": round(sum(s) / len(s), 4)}
    return res


def ecart(par_q: list[dict], a: str, b: str) -> dict:
    """précision@5(a) − précision@5(b), intervalle apparié par rééchantillonnage des questions."""
    d = [(sum(x["jugements"].get(l, False) for l in x["top"][a][:TOP]) -
          sum(x["jugements"].get(l, False) for l in x["top"][b][:TOP])) / TOP for x in par_q]
    n = len(d)
    rng = random.Random(GRAINE)
    b_ = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(TIRAGES))
    e, bas, haut = sum(d) / n, b_[int(0.025 * TIRAGES)], b_[int(0.975 * TIRAGES) - 1]
    return {"ecart": round(e, 4), "intervalle_95": [round(bas, 4), round(haut, 4)], "gagne": e >= 0.05 and bas > 0}


def principal(appel=None) -> int:
    import decouverte_ia as dia
    import preselection
    import recherche_boucle as rb
    import recherche_briques as rbq
    import recherche_question as rq
    dia.MAX_APPELS = max(dia.MAX_APPELS, 2 * N_QUESTIONS)
    c, v = ri.ouvrir(), rh.ouvrir_vecteurs()
    plongeur = preselection.plongeur_fastembed()
    ajout = rh.calculer_vecteurs(c, v, plongeur, depuis=(date.today() - timedelta(days=FENETRE_JOURS)).isoformat())
    print(f"vecteurs ajoutés avant le banc : {ajout}", flush=True)
    toutes, _ = rb.lire(ri.INDEX.parent / "jugements.jsonl")
    stats, carnet = rb.stats_sources(c, toutes), rbq.charger()

    def chercher_q(c_, texte):
        return rq.chercher_question(c_, texte, 200, plongeur, stats, carnet=carnet)
    auj = date.today()
    compteur = dia.Compteur()
    rng = random.Random(GRAINE)
    par_q, sans_juge = [], 0
    for i, q in enumerate(questions(), 1):
        top, fen = versions(c, v, q, auj, plongeur, chercher_q)
        union = sorted({l for k in JUGEES for l in top[k][:TOP]})
        rng.shuffle(union)
        ids = {str(j + 1): l for j, l in enumerate(union)}
        j = juger(q, [(k, fen[l][0], fen[l][2]) for k, l in ids.items()], compteur, appel)
        if j is None:
            sans_juge += 1
            continue
        jug = {ids[k]: u for k, u in j.items() if k in ids}
        par_q.append({"id": q["id"], "question": q["question"], "top": {k: top[k][:TOP] for k in VERSIONS},
                      "jugements": jug, "titres": {l: fen[l][0] for l in union}})
        print(f"{i}/{N_QUESTIONS} jugée ({len(union)} titres)", flush=True)
    res = {"preenregistrement": "preenregistrements/recherche-hybride.md", "date": auj.isoformat(),
           "questions_jugees": len(par_q), "sans_juge": sans_juge, "modeles": dict(compteur.modeles),
           "appels": compteur.appels, "jetons": [compteur.entree, compteur.sortie]}
    if par_q:
        res["mesures"] = mesures(par_q)
        res["C_contre_Q"] = ecart(par_q, "C", "Q")
        res["C_contre_A"] = ecart(par_q, "C", "A")
        res["D_contre_C"] = ecart(par_q, "D", "C")
        res["verdict"] = {"C_remplace_Q": res["C_contre_Q"]["gagne"], "C_remplace_A": res["C_contre_A"]["gagne"],
                          "reclassement_ajoute": res["D_contre_C"]["gagne"]}
    res["detail"] = par_q
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res.get(k) for k in ("questions_jugees", "sans_juge", "mesures", "C_contre_Q", "C_contre_A",
                                              "D_contre_C", "verdict", "modeles")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
