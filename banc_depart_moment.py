"""Essai « point de départ quand une décision est programmée » (preenregistrements/depart-moment.md, validé par l'auteur le
2026-12-12 à 17 h 05 ; précisions techniques écrites avant toute donnée). UNE seule passe, sur le serveur (clés de
recherche bornée et du modèle).
    python banc_depart_moment.py --n 60 --budget 3
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REGISTRE = Path("registre")
FICHIER = REGISTRE / "banc-depart-moment.jsonl"
RESUME = REGISTRE / "banc-depart-moment.json"
MODELE = "azure_ai/gpt-5-mini"
GRAINE, TIRAGES = 20261212, 2000
LIBELLE_TAUX = "TAUX DE BASE (part de OUI parmi les questions semblables déjà résolues, calculée par le code)"
LIBELLE_DEPART = ("POINT DE DÉPART (avis du modèle seul : la question se joue à une date de décision programmée, "
                  "connue d'avance)")


def vers_depart(consigne: str) -> str:
    """Version 2 : la ligne du taux de base devient le point de départ ; « taux de base » → « point de départ »."""
    return (consigne.replace(LIBELLE_TAUX, LIBELLE_DEPART).replace("taux de base", "point de départ")
            .replace("Taux de base", "Point de départ"))


def consigne_seul(consigne_a: str) -> str:
    """Avis du modèle seul : la consigne du bras A du banc sans la ligne du taux de base (le bras A du bot ne le reçoit pas)."""
    lignes = [l for l in consigne_a.splitlines() if not l.startswith("TAUX DE BASE")]
    return "\n".join(lignes).replace("Pars du taux de base, puis ajuste selon ce que montrent les recherches.",
                                     "Estime la probabilité d'après la question et les recherches.")


def perte(p: float, y: int) -> float:
    p = min(0.99, max(0.01, p))
    return -math.log(p if y else 1 - p)


def resumer(ls: list[dict]) -> dict:
    ok = [x for x in ls if x.get("p_v1") is not None and x.get("p_v2") is not None and not x.get("exclue")]
    if not ok:
        return {"questions": 0, "gagne": False}
    d = [perte(x["p_v2"], x["issue"]) - perte(x["p_v1"], x["issue"]) for x in ok]
    rng = random.Random(GRAINE)
    boots = sorted(sum(d[rng.randrange(len(d))] for _ in d) / len(d) for _ in range(TIRAGES))
    ic = [boots[int(0.025 * TIRAGES)], boots[int(0.975 * TIRAGES) - 1]]
    delta = sum(d) / len(d)
    return {"preenregistrement": "preenregistrements/depart-moment.md", "questions": len(ok),
            "exclues": sum(1 for x in ls if x.get("exclue")),
            "perte_v1": sum(perte(x["p_v1"], x["issue"]) for x in ok) / len(ok),
            "perte_v2": sum(perte(x["p_v2"], x["issue"]) for x in ok) / len(ok),
            "perte_avis_seul": sum(perte(x["p_seul"], x["issue"]) for x in ok if x.get("p_seul") is not None) / len(ok),
            "delta": delta, "ic95": ic, "gagne": bool(delta < 0 and ic[1] < 0),
            "verdict": ("la version 2 gagne : le bot partira de l'avis du modèle seul quand une décision du calendrier "
                        "tombe dans la période (procédure habituelle)") if delta < 0 and ic[1] < 0 else
                       "la version 2 ne gagne pas : le point de départ reste celui des questions semblables",
            "cout_usd": round(sum(x.get("cout_usd", 0) for x in ls), 4)}


def candidates() -> list[dict]:
    import banc_jugement as bj
    import banc_jugement_alphabet as bja
    import moments
    Q = [q for q in moments.questions_fb() if q.get("issue") in (0, 1)]
    xs = bj.cohorte_complete([json.loads(l) for l in bj.REGISTRE.read_text(encoding="utf-8").splitlines() if l.strip()])
    bj.calculer(xs)
    p_s = {(x["source"], str(x["id"]), x["jeu"]): x for x in xs}
    debut = date.fromisoformat(min(q["jeu"][:10] for q in Q)) - timedelta(days=200)
    fin = date.fromisoformat(max(q["resolue_le"][:10] for q in Q)) + timedelta(days=200)
    M = [m for m in moments.construire(debut, fin) if m["_type"] in moments.AVEC_HISTORIQUE
         and m["origine"].startswith("calendrier (")]
    idx = moments._index(M)
    out = []
    for q in Q:
        x = p_s.get((q["source"], str(q["id"]), q["jeu"]))
        if x is None or x.get("p_S") is None:
            continue
        vrai = moments.au_registre(q, idx)
        if vrai:
            out.append({**x, "moments": sorted({m.get("evenement", m.get("nom", "")) for m in vrai})[:5]})
    return sorted(out, key=bja.rang)


async def principal(n: int, budget: float) -> int:
    from forecasting_tools import MonetaryCostManager
    import alphabet_modeles as am
    import alphabet_pipeline as ap
    import alphabet_retro as ar
    import banc_forecastbench as fb
    import banc_jugement_alphabet as bja
    import trace_recherche as tr
    if not ar.recherche_bornee_disponible():
        print("Il faut une recherche bornable dans le temps (EXA_API_KEY ou TINYFISH_API_KEY). Rien n'est lancé.")
        return 1
    cand = candidates()
    print(f"{len(cand)} questions candidates (décision du calendrier dans la période).")
    deja = {x["question_id"]: x for x in (json.loads(l) for l in FICHIER.read_text(encoding="utf-8").splitlines() if l.strip())} \
        if FICHIER.exists() else {}
    faites = sum(1 for x in deja.values() if x.get("p_v1") is not None and x.get("p_v2") is not None)
    cumul = sum(x.get("cout_usd", 0) for x in deja.values())
    textes: dict[str, dict] = {}

    async def demander(consigne: str) -> dict:
        return ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=300, allowed_tries=2).invoke(consigne))

    REGISTRE.mkdir(exist_ok=True)
    with FICHIER.open("a", encoding="utf-8") as f:
        for x in cand:
            qid = f'{x["source"]}:{x["id"]}:{x["jeu"]}'
            if faites >= n:
                break
            if qid in deja:
                continue
            if cumul >= budget:
                print(f"Plafond atteint : {cumul:.2f} $. Arrêt.")
                break
            if x["jeu"] not in textes:
                try:
                    qs = await fb._json(f"{fb.DEPOT}/question_sets/{x['jeu']}-llm.json")
                    textes[x["jeu"]] = {str(q["id"]): q for q in qs.get("questions", [])}
                except Exception:
                    textes[x["jeu"]] = {}
            src = textes[x["jeu"]].get(str(x["id"]))
            if not src:
                continue
            q = {"titre": x["titre"], "cloture": x["cloture"],
                 "criteres": str(src.get("market_info_resolution_criteria") or src.get("resolution_criteria") or ""),
                 "contexte": str(src.get("background") or "")}       # jamais freeze_datetime_value ni source_intro
            p_s = float(x["p_S"])
            res, exclue = {}, False
            with MonetaryCostManager() as cm:
                info = datetime.fromisoformat(x["jeu"]).replace(tzinfo=timezone.utc)
                rech, du_cache = await tr.chercher_fige(qid, x["titre"], info, ar.chercher_avant)
                try:                                                    # version 1 : comme aujourd'hui
                    r = await demander(bja.consigne_notes(q, p_s, rech, x["jeu"]))
                    notes = bja.lire_notes(r)
                    exclue = exclue or bool(r.get("connait_issue"))
                    r = await demander(bja.consigne_finale(q, p_s, notes, rech, x["jeu"]))
                    res["p_v1"] = min(0.99, max(0.01, float(r["p"])))
                    exclue = exclue or bool(r.get("connait_issue"))
                except Exception as e:
                    res["erreur_v1"] = f"{type(e).__name__}: {e}"[:200]
                try:                                                    # version 2 : avis seul, puis M
                    r = await demander(consigne_seul(bja.consigne_a(q, p_s, rech, x["jeu"])))
                    p0 = min(0.99, max(0.01, float(r["p"])))
                    res["p_seul"] = p0
                    exclue = exclue or bool(r.get("connait_issue"))
                    r = await demander(vers_depart(bja.consigne_notes(q, p0, rech, x["jeu"])))
                    notes2 = bja.lire_notes(r)
                    exclue = exclue or bool(r.get("connait_issue"))
                    r = await demander(vers_depart(bja.consigne_finale(q, p0, notes2, rech, x["jeu"])))
                    res["p_v2"] = min(0.99, max(0.01, float(r["p"])))
                    exclue = exclue or bool(r.get("connait_issue"))
                except Exception as e:
                    res["erreur_v2"] = f"{type(e).__name__}: {e}"[:200]
                cout = float(cm.current_usage or 0)
            ligne = {"question_id": qid, "jeu": x["jeu"], "titre": x["titre"], "moments": x["moments"],
                     "issue": x["issue"], "p_S": p_s, **res, "exclue": exclue, "recherche_cache": du_cache,
                     "modele": MODELE, "cout_usd": round(cout, 4),
                     "licence": "ForecastBench, Forecasting Research Institute, CC BY-SA 4.0"}
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            f.flush()
            cumul += cout
            if res.get("p_v1") is not None and res.get("p_v2") is not None:
                faites += 1
            print(f"{qid[:50]} : v1 {res.get('p_v1')} · seul {res.get('p_seul')} · v2 {res.get('p_v2')} · "
                  f"issue {x['issue']} · {cout:.4f} $", flush=True)
    ls = [json.loads(l) for l in FICHIER.read_text(encoding="utf-8").splitlines() if l.strip()]
    r = resumer(ls)
    RESUME.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--n", type=int, default=60)
    a.add_argument("--budget", type=float, default=3.0)
    args = a.parse_args()
    raise SystemExit(asyncio.run(principal(args.n, args.budget)))
