"""Mesure « familles sans étapes programmées » (preenregistrements/familles-sans-etapes.md, validé par l'auteur le
2026-12-13 à 6 h 52). UNE seule passe, sur le serveur (clés de recherche bornée et du modèle).
    python banc_familles_etapes.py --n 25 --budget 3
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import banc_depart_moment as bdm

REGISTRE = Path("registre")
FICHIER = REGISTRE / "banc-familles-etapes.jsonl"
RESUME = REGISTRE / "banc-familles-etapes.json"
MODELE = "azure_ai/gpt-5-mini"
GRAINE, TIRAGES = 20261213, 2000
GROUPES = {"conflit": {"conflit_escalade"},
           "accords_rencontres": {"accord_conflit", "accord_general", "rencontre"},
           "elections_maintien": {"election", "maintien"},
           "procedures": {"procedure_legislative", "justice", "autorisation_reglementaire", "action_executive"},
           "technologie_entreprises": {"technologie_ia", "entreprise"}}


def groupe(titre: str) -> str | None:
    import familles_situation as fs
    f = fs.familles(titre or "")
    if not f:
        return None
    return next((g for g, s in GROUPES.items() if f[0] in s), None)


def perte(p: float, y: int) -> float:
    p = min(0.99, max(0.01, p))
    return -math.log(p if y else 1 - p)


def holm(ps: dict[str, float], alpha: float = 0.05) -> dict[str, bool]:
    ordre = sorted(ps, key=ps.get)
    garde, m = {}, len(ps)
    arret = False
    for i, g in enumerate(ordre):
        if not arret and ps[g] <= alpha / (m - i):
            garde[g] = True
        else:
            arret = True
            garde[g] = False
    return garde


def resumer(ls: list[dict]) -> dict:
    rng = random.Random(GRAINE)
    out, ps = {}, {}
    for g in GROUPES:
        ok = [x for x in ls if x.get("groupe") == g and x.get("p_M") is not None and not x.get("exclue")]
        if not ok:
            out[g] = {"questions": 0}
            ps[g] = 1.0
            continue
        d = [perte(x["p_M"], x["issue"]) - perte(x["p_S"], x["issue"]) for x in ok]
        boots = sorted(sum(d[rng.randrange(len(d))] for _ in d) / len(d) for _ in range(TIRAGES))
        delta = sum(d) / len(d)
        ps[g] = sum(1 for b in boots if b <= 0) / TIRAGES
        out[g] = {"questions": len(ok), "perte_M": round(sum(perte(x["p_M"], x["issue"]) for x in ok) / len(ok), 4),
                  "perte_pS": round(sum(perte(x["p_S"], x["issue"]) for x in ok) / len(ok), 4),
                  "delta": round(delta, 4), "ic95": [round(boots[int(0.025 * TIRAGES)], 4),
                                                     round(boots[int(0.975 * TIRAGES) - 1], 4)],
                  "p_unilateral": round(ps[g], 4)}
    garde = holm(ps)
    perdent = [g for g in GROUPES if out[g].get("questions") and out[g]["delta"] > 0 and garde[g]]
    for g in GROUPES:
        out[g]["perd"] = g in perdent
    return {"preenregistrement": "preenregistrements/familles-sans-etapes.md", "groupes": out, "perdent": perdent,
            "exclues": sum(1 for x in ls if x.get("exclue")),
            "verdict": (f"construire les fiches de : {', '.join(perdent)}" if perdent else
                        "aucun groupe ne perd : la décision du 2 décembre est retirée du registre"),
            "cout_usd": round(sum(x.get("cout_usd", 0) for x in ls), 4)}


def candidates() -> list[dict]:
    import banc_jugement as bj
    import banc_jugement_alphabet as bja
    import moments
    xs = bj.cohorte_complete([json.loads(l) for l in bj.REGISTRE.read_text(encoding="utf-8").splitlines() if l.strip()])
    bj.calculer(xs)
    Q = [x for x in xs if x.get("source") in ("polymarket", "manifold", "infer") and x.get("issue") in (0, 1)
         and x.get("p_S") is not None and x.get("jeu") and x.get("resolue_le")]
    debut = date.fromisoformat(min(q["jeu"][:10] for q in Q)) - timedelta(days=200)
    fin = date.fromisoformat(max(q["resolue_le"][:10] for q in Q)) + timedelta(days=200)
    M = [m for m in moments.construire(debut, fin) if m["_type"] in moments.AVEC_HISTORIQUE
         and m["origine"].startswith("calendrier (")]
    idx = moments._index(M)
    out = []
    for q in Q:
        g = groupe(q["titre"])
        if g:
            out.append({**q, "groupe": g, "calendrier": bool(moments.au_registre(q, idx))})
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
    print(f"{len(cand)} questions candidates : " + ", ".join(f"{g} {sum(1 for x in cand if x['groupe'] == g)}" for g in GROUPES))
    deja = {x["question_id"]: x for x in (json.loads(l) for l in FICHIER.read_text(encoding="utf-8").splitlines() if l.strip())} \
        if FICHIER.exists() else {}
    faites = {g: sum(1 for x in deja.values() if x.get("groupe") == g and x.get("p_M") is not None) for g in GROUPES}
    cumul = sum(x.get("cout_usd", 0) for x in deja.values())
    textes: dict[str, dict] = {}

    async def demander(consigne: str) -> dict:
        return ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=300, allowed_tries=2).invoke(consigne))

    REGISTRE.mkdir(exist_ok=True)
    with FICHIER.open("a", encoding="utf-8") as f:
        for x in cand:
            g = x["groupe"]
            qid = f'{x["source"]}:{x["id"]}:{x["jeu"]}'
            if all(v >= n for v in faites.values()):
                break
            if faites[g] >= n or qid in deja:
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
            res, exclue, cout = {}, False, 0.0
            with MonetaryCostManager() as cm:
                info = datetime.fromisoformat(x["jeu"]).replace(tzinfo=timezone.utc)
                rech, du_cache = await tr.chercher_fige(qid, x["titre"], info, ar.chercher_avant)
                try:
                    p0, transf = p_s, (lambda c: c)
                    if x["calendrier"]:                                 # comme le bot : départ = avis seul
                        r = await demander(bdm.consigne_seul(bja.consigne_a(q, p_s, rech, x["jeu"])))
                        p0, transf = min(0.99, max(0.01, float(r["p"]))), bdm.vers_depart
                        exclue = exclue or bool(r.get("connait_issue"))
                    r = await demander(transf(bja.consigne_notes(q, p0, rech, x["jeu"])))
                    notes = bja.lire_notes(r)
                    exclue = exclue or bool(r.get("connait_issue"))
                    r = await demander(transf(bja.consigne_finale(q, p0, notes, rech, x["jeu"])))
                    res["p_M"] = min(0.99, max(0.01, float(r["p"])))
                    res["p_depart"] = p0
                    exclue = exclue or bool(r.get("connait_issue"))
                except Exception as e:
                    res["erreur"] = f"{type(e).__name__}: {e}"[:200]
                cout = float(cm.current_usage or 0)
            ligne = {"question_id": qid, "jeu": x["jeu"], "titre": x["titre"], "groupe": g, "calendrier": x["calendrier"],
                     "issue": x["issue"], "p_S": p_s, **res, "exclue": exclue, "recherche_cache": du_cache,
                     "modele": MODELE, "cout_usd": round(cout, 4),
                     "licence": "ForecastBench, Forecasting Research Institute, CC BY-SA 4.0"}
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            f.flush()
            cumul += cout
            if res.get("p_M") is not None:
                faites[g] += 1
            print(f"{g} {qid[:40]} : M {res.get('p_M')} · S {p_s:.3f} · issue {x['issue']} · {cout:.4f} $", flush=True)
    ls = [json.loads(l) for l in FICHIER.read_text(encoding="utf-8").splitlines() if l.strip()]
    r = resumer(ls)
    RESUME.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--n", type=int, default=25)
    a.add_argument("--budget", type=float, default=3.0)
    args = a.parse_args()
    raise SystemExit(asyncio.run(principal(args.n, args.budget)))
