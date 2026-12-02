"""Tirage des questions du nouveau test de lecture (preenregistrements/lecture-reprise-seuil-echeance.md, 2026-12-02).

Questions binaires Metaculus absentes des jeux ForecastBench ; textes seuls, jamais la prévision de la communauté.
Jeton METACULUS_TOKEN. Une requête toutes les 0,5 s.

    python tirage_reprise_lecture.py
Sortie : registre/reprise-lecture-echantillon.json
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

import familles_situation as fs

API = "https://www.metaculus.com/api/posts/"
NIVEAU = os.environ.get("TIRAGE_SUITE") or "0"   # 1 : lecture-mecanique-distillation.md ; 3 : lecture-v3.md
SUITE = NIVEAU in ("1", "3", "4")
SORTIE = Path({"1": "registre/reprise2-lecture-echantillon.json", "3": "registre/reprise3-lecture-echantillon.json",
               "4": "registre/reserve-lecture.jsonl"}.get(NIVEAU, "registre/reprise-lecture-echantillon.json"))
RESERVE = NIVEAU == "4"     # 2026-12-02 (auteur, 16 h 45 : « à la main ») : questions nouvellement ouvertes, mises de
                            # côté sans être lues jusqu'à 300 pour le test v3 ; s'ajoutent à chaque passage
GRAINE = {"1": 20261204, "3": 20261208}.get(NIVEAU, 20261203)
STATUTS = ("resolved",) if NIVEAU == "3" else ("open",) if NIVEAU == "4" else ("open", "closed")
N_DATE, N_SEUIL = 340, 300
FAMILLE1 = {"marche_prix", "statistique_publiee", "banque_centrale"}


async def deja_vus() -> set[str]:
    import banc_forecastbench as fb
    vus = set()
    for j in sorted(fb.jeux_candidats(date.today(), date(2024, 7, 1), n_max=80)):
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        except Exception:
            continue
        vus |= {q["id"] for q in qs.get("questions", []) if q.get("source") == "metaculus" and isinstance(q.get("id"), str)}
    p = Path("registre/metaculus-echeances.json")
    if p.exists():
        vus |= set(json.loads(p.read_text(encoding="utf-8"))["questions"])
    if Path("registre/reserve-lecture.jsonl").exists():
        vus |= {json.loads(l)["id"] for l in Path("registre/reserve-lecture.jsonl").read_text(encoding="utf-8")
                .splitlines() if l.strip()}
    for nom in ("reprise-lecture-echantillon.json", "reprise2-lecture-echantillon.json",
                "reprise3-lecture-echantillon.json"):
        e = Path("registre") / nom
        if SUITE and e.exists():
            E = json.loads(e.read_text(encoding="utf-8"))
            vus |= {x["id"] for x in E["date_limite"] + E["seuil"]}
    ent = Path("registre/lecture-petit-modele-entrainement.json")
    if NIVEAU == "3" and ent.exists():                 # par prudence : aucune question déjà étiquetée
        D = json.loads(ent.read_text(encoding="utf-8"))
        vus |= {re.sub(r"^\w+:", "", str(x.get("id", ""))) for x in D.get("seuil", []) + D.get("date", [])}
    return vus


def collecter(vus: set[str]) -> list[dict]:
    tete = {"Authorization": f"Token {os.environ.get('METACULUS_TOKEN', '')}", "Accept": "application/json"}
    out, offset = [], 0
    with httpx.Client(timeout=40, headers=tete) as c:
        for statut in STATUTS:
            offset = 0
            while offset < (9000 if NIVEAU == "3" else 6000):
                try:
                    r = c.get(API, params={"statuses": statut, "forecast_type": "binary", "limit": 100,
                                           "offset": offset, "order_by": "-published_at"})
                    if r.status_code == 429:
                        time.sleep(30)
                        continue
                    r.raise_for_status()
                except Exception as e:
                    print(f"{statut} {offset} : {type(e).__name__}", flush=True)
                    break
                res = r.json().get("results") or []
                if not res:
                    break
                for p in res:
                    q = p.get("question") or {}
                    if q.get("type") != "binary" or str(p.get("id")) in vus:
                        continue
                    out.append({"id": str(p["id"]), "question": p.get("title") or q.get("title") or "",
                                "resolution_criteria": q.get("resolution_criteria") or "",
                                "fine_print": q.get("fine_print") or "",
                                "background": (q.get("description") or "")[:1500]})
                offset += 100
                time.sleep(0.5)
                print(f"{statut} {offset} : {len(out)} questions", flush=True)
    uniques = {x["id"]: x for x in out}
    return sorted(uniques.values(), key=lambda x: int(x["id"]))


def main() -> int:
    if RESERVE:
        vus = asyncio.run(deja_vus())
        neuves = [x for x in collecter(vus) if x.get("resolution_criteria")]
        with SORTIE.open("a", encoding="utf-8") as f:
            for x in neuves:
                f.write(json.dumps({**x, "mise_de_cote_le": datetime.now(timezone.utc).isoformat(timespec="minutes")},
                                   ensure_ascii=False) + "\n")
        total = sum(1 for l in SORTIE.read_text(encoding="utf-8").splitlines() if l.strip())
        print(f"{len(neuves)} question(s) nouvelle(s) mise(s) de côté ; réserve : {total} (objectif 300)")
        return 0
    if SORTIE.exists():                              # 2026-12-02 : ne jamais écraser un échantillon de test déjà tiré
        print(f"{SORTIE} existe déjà : rien n'est retiré (choisir l'autre valeur de « suite »).")
        return 1
    vus = asyncio.run(deja_vus())
    tout = collecter(vus)
    hasard = random.Random(GRAINE)
    date_lim = hasard.sample(tout, min(N_DATE, len(tout)))
    if SUITE:                                    # deux tests disjoints : le seuil se tire hors de l'échantillon de date
        pris = {x["id"] for x in date_lim}
        tout_seuil = [x for x in tout if x["id"] not in pris]
    else:
        tout_seuil = tout
    f1 = [x for x in tout_seuil if re.search(r"\d", x["question"]) and (SUITE or set(fs.familles(x["question"])) & FAMILLE1)]
    seuil = hasard.sample(f1, min(N_SEUIL, len(f1)))
    SORTIE.write_text(json.dumps({"tire_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                  "graine": GRAINE, "vivier": len(tout), "vivier_famille1": len(f1),
                                  "date_limite": date_lim, "seuil": seuil}, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    print(f"vivier {len(tout)} ; date limite {len(date_lim)} ; famille 1 {len(f1)} → seuil {len(seuil)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
