"""Banc de lecture du seuil, du sens et de l'unité (preenregistrements/lecture-seuils-famille1.md, 2026-12-02).

    python banc_seuils.py professeur --budget 0.5   # étiquettes du professeur (gpt-5-mini), développement et test
    python banc_seuils.py echantillon               # 30 questions du test pour l'auteur (registre/banc-seuils-echantillon.md)
    python banc_seuils.py dev                       # règles contre professeur, développement
    python banc_seuils.py test                      # un seul passage, registre/banc-seuils.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import familles_situation as fs
import lecture_regles as lr

PROF = Path("registre/banc-seuils-professeur.jsonl")
ECH = Path("registre/banc-seuils-echantillon.md")
SORTIE = Path("registre/banc-seuils.json")
CONTROLEUR = Path("registre/banc-seuils-controleur.json")   # amendement 1 : vérité du contrôleur pour sens et unité
PLATEFORMES = {"metaculus", "polymarket", "kalshi", "manifold", "infer"}
FAMILLE1 = {"marche_prix", "statistique_publiee", "banque_centrale"}
MODELE = "azure_ai/gpt-5-mini"
GRAINE = 20261202
CONSIGNE = """Lis cette question de prévision et rends UNIQUEMENT un objet JSON :
{"seuil": nombre ou null, "sens": "au-dessus" | "au-dessous" | "egal_ou_intervalle" | null, "unite": "pourcentage" | "monnaie" | "points_de_base" | "nombre" | null}
- seuil : le nombre qui décide l'issue (ex. 100000 pour « Bitcoin above $100,000 » ; 1.5e12 pour « 1.5 trillion » ;
  4 pour « 4% »). PAS une année, une date, un nom de produit ou un rang. null s'il n'y a pas de tel nombre.
- sens : de quel côté du seuil la réponse est OUI.
QUESTION : {q}
CRITÈRES : {c}"""


async def selection() -> list[dict]:
    import banc_forecastbench as fb
    vus: dict = {}
    for j in sorted(fb.jeux_candidats(date.today(), date(2024, 7, 1), n_max=80)):
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        except Exception:
            continue
        for q in qs.get("questions", []):
            if (q.get("source") in PLATEFORMES and isinstance(q.get("id"), str) and re.search(r"\d", q["question"])
                    and set(fs.familles(q["question"])) & FAMILLE1):
                vus.setdefault((q["source"], q["id"]), {"jeu": j, **{k: q.get(k) for k in (
                    "source", "id", "question", "resolution_criteria", "market_info_resolution_criteria")}})
    return list(vus.values())


async def professeur(budget: float) -> int:
    import alphabet_modeles as am
    import alphabet_pipeline as ap
    from forecasting_tools import MonetaryCostManager
    faits = {(json.loads(l)["source"], json.loads(l)["id"]) for l in PROF.read_text(encoding="utf-8").splitlines()
             if l.strip()} if PROF.exists() else set()
    qs = await selection()
    print(f"{len(qs)} questions de la famille 1 avec un nombre", flush=True)
    cumul = 0.0
    with PROF.open("a", encoding="utf-8") as f:
        for q in qs:
            if (q["source"], q["id"]) in faits:
                continue
            if cumul >= budget:
                print(f"Plafond atteint ({cumul:.2f} $)."); break
            crit = " ".join(str(q.get(k) or "") for k in ("market_info_resolution_criteria", "resolution_criteria")
                            if str(q.get(k) or "") not in ("", "N/A"))[:1500]
            with MonetaryCostManager() as cm:
                try:
                    r = ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=120, allowed_tries=2).invoke(
                        CONSIGNE.replace("{q}", q["question"][:600]).replace("{c}", crit)))
                    etiq = {k: r.get(k) for k in ("seuil", "sens", "unite")}
                except Exception as e:
                    etiq = {"erreur": type(e).__name__}
                cout = float(cm.current_usage or 0)
            cumul += cout
            f.write(json.dumps({**q, "partie": "test" if q["jeu"] >= "2026-01-01" else "dev", "professeur": etiq,
                                "cout_usd": round(cout, 5)}, ensure_ascii=False) + "\n")
            f.flush()
    print(f"coût {cumul:.2f} $")
    return 0


def lignes(partie: str) -> list[dict]:
    L = [json.loads(l) for l in PROF.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [x for x in L if x["partie"] == partie and "erreur" not in x["professeur"]]


def echantillon() -> int:
    L = lignes("test")
    tir = random.Random(GRAINE).sample(L, min(30, len(L)))
    md = ["# Contrôle du professeur : 30 questions du test (graine 20261202)", "",
          "Pour chaque ligne : le seuil, le sens et l'unité lus par le professeur sont-ils justes ?", "",
          "| # | question | seuil | sens | unité |", "|---|---|---|---|---|"]
    for i, x in enumerate(tir, 1):
        p = x["professeur"]
        md.append(f"| {i} | {x['question'][:160].replace('|', '/')} | {p.get('seuil')} | {p.get('sens')} | {p.get('unite')} |")
    ECH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


def juste(champ: str, lu, vrai) -> bool:
    if champ == "seuil" and isinstance(vrai, list) and vrai:
        vrai = vrai[0]                       # intervalle [a, b] : l'extracteur rend la borne basse (amendement 2)
    if champ == "seuil":
        try:
            a, b = float(lu), float(vrai)
            return abs(a - b) <= 0.005 * max(abs(b), 1e-9)
        except (TypeError, ValueError):
            return False
    return str(lu) == str(vrai)


def evaluer(L: list[dict], exemples: int = 0) -> dict:
    res, err = {}, {}
    for champ in ("seuil", "sens", "unite"):
        n = rendus = justes = faux_positifs = 0
        e = []
        for x in L:
            vrai = x["professeur"].get(champ)
            lu = lr.lire_seuil({k: x.get(k) for k in ("question", "resolution_criteria",
                                                     "market_info_resolution_criteria")}).get(champ)
            if vrai is None:
                if lu is not None:
                    faux_positifs += 1
                    if len(e) < exemples:
                        e.append({"q": x["question"][:160], "lu": lu, "vrai": None})
                continue
            n += 1
            if lu is not None:
                rendus += 1
                if juste(champ, lu, vrai):
                    justes += 1
                elif len(e) < exemples:
                    e.append({"q": x["question"][:160], "lu": lu, "vrai": vrai})
        exa = justes / (rendus + faux_positifs) if (rendus + faux_positifs) else None
        res[champ] = {"n_avec_valeur": n, "rendus": rendus, "justes": justes, "faux_positifs": faux_positifs,
                      "exactitude": round(exa, 4) if exa is not None else None,
                      "taux_reponse": round(rendus / n, 4) if n else None}
        res[champ]["atteint"] = bool(exa is not None and exa >= 0.95 and n and rendus / n >= 0.90)
        err[champ] = e
    return {"champs": res, **({"erreurs": err} if exemples else {})}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("professeur", "echantillon", "dev", "test"))
    a.add_argument("--budget", type=float, default=0.5)
    o = a.parse_args()
    if o.mode == "professeur":
        sys.exit(asyncio.run(professeur(o.budget)))
    if o.mode == "echantillon":
        sys.exit(echantillon())
    if o.mode == "dev":
        print(json.dumps(evaluer(lignes("dev"), exemples=15), ensure_ascii=False, indent=1)); sys.exit(0)
    L = lignes("test")
    remplaces = []
    if CONTROLEUR.exists():
        C = {c["id"]: c for c in json.loads(CONTROLEUR.read_text(encoding="utf-8"))}
        remplaces = ["sens", "unite"]       # écart professeur / contrôleur sur 30 : seuil 1, sens 12, unité 3
        assert set(C) >= {x["id"] for x in L}, "contrôleur incomplet"
        for x in L:
            x["professeur"] = {**x["professeur"], **{k: C[x["id"]][k] for k in remplaces}}
    r = evaluer(L, exemples=15)
    r["meta"] = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "n": len(L),
                 "verite_controleur": remplaces}
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r["champs"], ensure_ascii=False, indent=1))
