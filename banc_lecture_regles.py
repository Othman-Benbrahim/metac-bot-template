"""Banc de lecture par règles, famille 1 (preenregistrements/lecture-regles-famille1.md, 2026-12-02).

    python banc_lecture_regles.py dev [--dossier D]   # jeux < 2026-01-01 (développement : regarder et ajuster)
    python banc_lecture_regles.py test               # jeux 2026 (un seul passage ; écrit registre/banc-lecture-regles.json)

Vérité : métadonnées ForecastBench (jamais lues par l'extracteur). Aucun appel de modèle.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import lecture_regles as lr

SORTIE = Path("registre/banc-lecture-regles.json")
PLATEFORMES = {"metaculus", "polymarket", "kalshi", "manifold", "infer"}
SERIES = {"fred", "dbnomics", "yfinance", "acled"}
VISIBLE = ("question", "resolution_criteria", "background", "market_info_resolution_criteria")
R_EXPL_ACLED = re.compile(r"of (?:'([^']+)'|(fatalities)) over the past 360 days in (.+?)\.")


def verite(q: dict) -> dict:
    s = q["source"]
    v = {"gabarit": "plateforme" if s in PLATEFORMES else s}
    if s in ("fred", "dbnomics"):
        v["serie"] = q["id"]
    elif s == "yfinance":
        v["titres"] = q["id"]
    elif s == "acled":
        m = R_EXPL_ACLED.search(q.get("freeze_datetime_value_explanation") or "")
        if m:
            v["evenement"], v["pays"] = (m.group(1) or m.group(2)), m.group(3).strip()
    elif s in PLATEFORMES:
        c = str(q.get("market_info_close_datetime") or "")
        if re.match(r"20\d\d-\d\d-\d\d", c):
            v["date_limite"] = c[:10]
    return v


def juste(champ: str, lu, vrai) -> bool:
    if champ == "date_limite":
        return abs((date.fromisoformat(lu) - date.fromisoformat(vrai)).days) <= 1
    return str(lu).strip().lower() == str(vrai).strip().lower()


def evaluer(questions: list[tuple[str, dict]], exemples: int = 0) -> dict:
    stats = defaultdict(lambda: {"n": 0, "rendus": 0, "justes": 0})
    par_source = defaultdict(lambda: defaultdict(lambda: {"n": 0, "rendus": 0, "justes": 0}))
    erreurs = defaultdict(list)
    for jeu, q in questions:
        v = verite(q)
        lu = lr.lire({k: q.get(k) for k in VISIBLE})
        for champ, vrai in v.items():
            for s in (stats[champ], par_source[q["source"]][champ]):
                s["n"] += 1
                if champ in lu:
                    s["rendus"] += 1
                    if juste(champ, lu[champ], vrai):
                        s["justes"] += 1
            if champ in lu and not juste(champ, lu[champ], vrai) and len(erreurs[champ]) < exemples:
                erreurs[champ].append({"source": q["source"], "q": q["question"][:200], "lu": lu[champ], "vrai": vrai})
            elif champ not in lu and len(erreurs[champ + "_abstention"]) < exemples:
                erreurs[champ + "_abstention"].append({"source": q["source"], "q": q["question"][:200], "vrai": vrai})
    f = lambda s: {**s, "exactitude": round(s["justes"] / s["rendus"], 4) if s["rendus"] else None,
                   "taux_reponse": round(s["rendus"] / s["n"], 4) if s["n"] else None}
    res = {"champs": {c: f(s) for c, s in stats.items()},
           "par_source": {src: {c: f(s) for c, s in d.items()} for src, d in par_source.items()}}
    for c, r in res["champs"].items():
        r["atteint"] = bool(r["exactitude"] is not None and r["exactitude"] >= 0.95 and r["taux_reponse"] >= 0.90)
    if exemples:
        res["erreurs"] = dict(erreurs)
    return res


def charger_dossier(d: Path, avant: str | None, apres: str | None) -> list[tuple[str, dict]]:
    out = []
    for f in sorted(d.glob("*.json")):
        j = f.stem[:10]
        if (avant and j >= avant) or (apres and j < apres):
            continue
        for q in json.loads(f.read_text())["questions"]:
            if isinstance(q.get("id"), str) and q["source"] in PLATEFORMES | SERIES:
                out.append((j, q))
    return out


async def test() -> int:
    import banc_forecastbench as fb
    jeux = sorted(fb.jeux_candidats(date.today(), date(2026, 1, 1), n_max=40))
    dev_ids = set()
    import glob
    dev = []
    for j in sorted(fb.jeux_candidats(date(2026, 1, 1), date(2024, 7, 1), n_max=60)):
        try:
            dev += [(q["source"], q["id"]) for q in (await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json"))["questions"]
                    if isinstance(q.get("id"), str)]
        except Exception:
            pass
    dev_ids = set(dev)
    questions, lus = [], []
    for j in jeux:
        if j < "2026-01-01":
            continue
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        except Exception as e:
            print(f"jeu {j} indisponible : {type(e).__name__}"); continue
        lus.append(j)
        questions += [(j, q) for q in qs["questions"] if isinstance(q.get("id"), str)
                      and q["source"] in PLATEFORMES | SERIES and (q["source"], q["id"]) not in dev_ids]
    vus, uniques = set(), []
    for j, q in questions:                       # une question par (source, id) : sa première apparition
        if (q["source"], q["id"]) not in vus:
            vus.add((q["source"], q["id"]))
            uniques.append((j, q))
    res = evaluer(uniques, exemples=15)
    res["meta"] = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "jeux_test": lus,
                   "questions": len(uniques), "retirees_vues_en_dev": len(questions) - len(uniques)}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"meta": res["meta"], "champs": res["champs"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("dev", "test"))
    a.add_argument("--dossier", default=None)
    o = a.parse_args()
    if o.mode == "dev":
        r = evaluer(charger_dossier(Path(o.dossier), "2026-01-01", None), exemples=12)
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        raise SystemExit(asyncio.run(test()))
