"""Essai préenregistré juge-agitation (preenregistrements/juge-agitation.md), ÉTAPE 1 : comptage des questions
admissibles, sans appel au modèle. Une seule passe : registre/juge-agitation-comptage.json n'est jamais réécrit."""
from __future__ import annotations

import glob
import gzip
import json
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
import seuils_prix as spx  # noqa: E402
from mise_au_point import marches_bots as mb  # noqa: E402

APRES = "2026-07-01"
INDICES = {"NASDAQCOM", "SP500", "DJIA"}
CRYPTOS = {"CBBTCUSD": "BTCUSDT", "CBETHUSD": "ETHUSDT"}
MINIMUM = 40


def seuils() -> dict:
    s = mb.Serie("NASDAQCOM")
    v = s.vente[np.array([("2004-01-01" <= j < "2016-01-01") for j in s.jours])]
    out = {"ventes_forcees_p90": float(np.nanpercentile(v, 90))}
    for nom, prod in CRYPTOS.items():
        f = mb.financement(prod)
        x = [x for j, x in f.items() if "2019-09-10" <= j < "2022-01-01"]
        out[f"financement_p90_{prod}"] = float(np.percentile(x, 90)) if x else None
    return out


def signal_fort(actif: str, jour: str, S: dict, ventes: dict) -> bool | None:
    if actif in INDICES:
        jours, v = ventes["jours"], ventes["v"]
        idx = [i for i, j in enumerate(jours) if j < jour]
        return None if not idx or np.isnan(v[idx[-1]]) else bool(v[idx[-1]] > S["ventes_forcees_p90"])
    prod = CRYPTOS[actif]
    f = mb.financement(prod)
    avant = sorted(j for j in f if j < jour)
    return None if not avant or S[f"financement_p90_{prod}"] is None else bool(f[avant[-1]] > S[f"financement_p90_{prod}"])


def compter() -> dict:
    S = seuils()
    s = mb.Serie("NASDAQCOM")                      # ventes forcées calculées sur le NASDAQ pour les trois indices
    ventes = {"jours": s.jours, "v": s.vente}
    resolues = set()
    for f in glob.glob(str(mb.REG / "forecastbench/resolutions-*.jsonl.gz")):
        for l in gzip.open(f, "rt"):
            r = json.loads(l)
            if r.get("resolved"):
                resolues.add((r.get("id"), r.get("source")))
    vus, lus, admis = set(), [], []
    for f in sorted(glob.glob(str(mb.REG / "forecastbench/questions-*.jsonl.gz"))):
        jeu = f.split("questions-")[1][:10]
        if jeu < APRES:
            continue
        for l in gzip.open(f, "rt"):
            q = json.loads(l)
            cle = (q.get("id"), q.get("source"), jeu)
            if cle in vus:
                continue
            vus.add(cle)
            t = q.get("question") or ""
            L = spx.lire(t)
            if not L or L["actif"] not in INDICES | set(CRYPTOS):
                continue
            jour = (q.get("freeze_datetime") or jeu)[:10]
            ligne = {"jeu": jeu, "id": q.get("id"), "source": q.get("source"), "actif": L["actif"], "titre": t[:160],
                     "resolue": (q.get("id"), q.get("source")) in resolues, "signal_fort": signal_fort(L["actif"], jour, S, ventes)}
            lus.append(ligne)
            if ligne["resolue"] and ligne["signal_fort"]:
                admis.append(ligne)
    return {"preenregistrement": "preenregistrements/juge-agitation.md", "seuils": S,
            "questions_lues_par_la_brique": len(lus), "resolues": sum(x["resolue"] for x in lus),
            "admissibles": len(admis), "minimum": MINIMUM, "suite": "essai arrêté : trop petit pour conclure" if len(admis) < MINIMUM else "étape 2",
            "detail_admissibles": admis, "detail_lues": lus}


if __name__ == "__main__":
    f = mb.REG / "juge-agitation-comptage.json"
    if f.exists():
        raise SystemExit("déjà compté : une seule passe")
    R = compter()
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: v for k, v in R.items() if not k.startswith("detail")})
