"""Banc de sécurité : recherche sans verdict et ancienneté des faits datés (2026-12-04).

Décision de l'auteur du 2026-12-04, 21 h 49 (« je te suis sur les nouvelles pistes »), après la question Palisades :
la synthèse de recherche ne donne plus de verdict (alphabet_recherche.sans_verdict) et chaque date complète reçoit
« [N days before today] » (alphabet_recherche.dater). Préenregistrement : preenregistrements/recherche-sans-verdict.md.

Questions : les 309 du banc jugement_alphabet dont la recherche GELÉE n'est pas vide. Sur chacune, M de gpt-5-mini
(notes puis jugement final, consignes du banc) DEUX fois, dans le même passage : avec la recherche telle quelle
(« avant ») et avec la recherche transformée (« après »). Comparaison appariée en perte log.
Règle : le changement reste SAUF si « après » est pire, intervalle 90 % par blocs entièrement au-dessus de zéro.

    python banc_anciennete.py --budget 3
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import alphabet_pipeline as ap
import alphabet_recherche as arch
import banc_forecastbench as fb
import banc_jugement_alphabet as bja
import banc_jugement_variantes as bv
import bras_m
import trace_recherche as tr

FICHIER = Path("registre/banc-anciennete.jsonl")
RESUME = Path("registre/banc-anciennete.json")
GPT = bv.GPT


def transformer(rech: str, jeu: str) -> tuple[str, int, bool]:
    """Recherche « après » : sans verdict, puis datée au jour de la question. Rend (texte, verdicts retirés, daté ?)."""
    t, nv = arch.sans_verdict(rech)
    d = arch.dater(t, date.fromisoformat(jeu[:10]))
    return d, nv, d != t


def lignes() -> list[dict]:
    return [json.loads(l) for l in FICHIER.read_text(encoding="utf-8").splitlines() if l.strip()] if FICHIER.exists() else []


def resumer(ls: list[dict]) -> dict:
    import score_registre as sr
    ok = [x for x in ls if x.get("p_avant") is not None and x.get("p_apres") is not None]
    pl = sr.log_score
    r = {"version_bot": ap.VERSION_BOT, "questions": len(ls), "n": len(ok),
         "note": "perte log, plus bas = mieux ; écart = après − avant (positif = le changement nuit)"}
    if not ok:
        return r
    n = len(ok)
    r.update(avant=round(sum(pl(x["p_avant"], x["issue"]) for x in ok) / n, 4),
             apres=round(sum(pl(x["p_apres"], x["issue"]) for x in ok) / n, 4),
             questions_datees=sum(bool(x.get("date_annotee")) for x in ok),
             verdicts_retires=sum(int(x.get("verdicts_retires") or 0) for x in ok), oui=sum(x["issue"] for x in ok))
    c = sr.critere_ombre_b([dict(x, p_B=x["p_avant"], o={"p": x["p_apres"]}) for x in ok], "o", "abstention",
                           exclure_vus=False, bloc_par="question", tout_juger=True)
    # le « verdict » interne de critere_ombre_b est rédigé pour une adoption : renommé pour ne pas tromper
    c = {("verdict_interne_adoption" if k == "verdict" else k): v for k, v in c.items()}
    r["critere"] = c
    iv = c.get("intervalle_90_par_blocs")
    r["verdict"] = ("changement RETIRÉ : la recherche transformée nuit (intervalle entièrement au-dessus de zéro)"
                    if iv and iv[0] > 0 else "changement GARDÉ : aucun tort démontré")
    return r


async def principal(budget: float) -> int:
    from forecasting_tools import MonetaryCostManager
    base = bv.base_banc()
    deja = {x["question_id"] for x in lignes()}
    textes: dict[str, dict] = {}
    cumul, pire = 0.0, 0.0
    FICHIER.parent.mkdir(parents=True, exist_ok=True)
    with FICHIER.open("a", encoding="utf-8") as f:
        for x in bja.candidates():
            qid = f'{x["source"]}:{x["id"]}:{x["jeu"]}'
            if qid not in base or qid in deja:
                continue
            # cache SEUL (relecture du 4 déc.) : jamais de recherche neuve, payante et hors plafond, pour ce banc
            brut = tr.lire_cache(qid)
            if brut is None:
                continue
            rech = arch.sans_foule(arch.filtrer(brut, retro=True))[0]     # même lecture que tr.chercher_fige
            if bras_m.recherche_vide(rech):
                continue                        # seulement la recherche gelée d'origine, non vide
            if fb.depasse(cumul, pire, budget):
                print(f"Plafond atteint ({cumul:.2f} $). Arrêt.")
                break
            if x["jeu"] not in textes:
                try:
                    qs = await fb._json(f"{fb.DEPOT}/question_sets/{x['jeu']}-llm.json")
                    textes[x["jeu"]] = {str(q["id"]): q for q in qs.get("questions", [])}
                except Exception:
                    textes[x["jeu"]] = {}
            src = textes[x["jeu"]].get(x["id"]) or {}
            q = {"titre": x["titre"], "cloture": x["cloture"],
                 "criteres": str(src.get("market_info_resolution_criteria") or src.get("resolution_criteria") or ""),
                 "contexte": str(src.get("background") or "")}
            p_b = float(base[qid]["p_B"])
            apres, nv, datee = transformer(rech, x["jeu"])
            res: dict = {"verdicts_retires": nv, "date_annotee": datee}
            with MonetaryCostManager() as cm:
                for cle, texte in (("p_avant", rech), ("p_apres", apres)):
                    try:
                        notes = bja.lire_notes(await bv.appeler(GPT, bja.consigne_notes(q, p_b, texte, x["jeu"])))
                        if len(notes) >= 4:
                            res[cle] = bv.borne((await bv.appeler(GPT, bja.consigne_finale(q, p_b, notes, texte, x["jeu"])))["p"])
                    except Exception as e:
                        res[f"erreur_{cle}"] = f"{type(e).__name__}: {e}"[:200]
                c = float(cm.current_usage or 0)
            f.write(json.dumps({"type": "banc_anciennete", "question_id": qid, "jeu": x["jeu"], "issue": x["issue"],
                                "p_B": p_b, **res, "cout_usd": round(c, 4), "version_bot": ap.VERSION_BOT,
                                "licence": "ForecastBench, Forecasting Research Institute, CC BY-SA 4.0"},
                               ensure_ascii=False) + "\n")
            f.flush()
            cumul, pire = cumul + c, max(pire, c)
            print(f"{qid[:46]} : avant {res.get('p_avant')} · après {res.get('p_apres')} · issue {x['issue']}")
    r = resumer(lignes())
    RESUME.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--budget", type=float, default=3.0)
    sys.exit(asyncio.run(principal(a.parse_args().budget)))
