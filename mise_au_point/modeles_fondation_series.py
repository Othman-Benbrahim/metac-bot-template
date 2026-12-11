"""Essai « modèles de fondation sur les questions de séries » (preenregistrements/modeles-fondation-series.md, validé
par l'auteur le 2026-12-11 à 20 h 42 ; Wikipédia écartée à 20 h 44 ; précisions techniques écrites avant tout calcul).
UNE seule passe. Chronos-Bolt Small et TimesFM 2.5 contre la fréquence passée d'une hausse, sur les questions FRED et
DBnomics de ForecastBench déjà résolues (lots du 2026-06-21 au 2026-11-22). Score de Brier.
    PYTHONPATH=. <env>/bin/python mise_au_point/modeles_fondation_series.py
"""
from __future__ import annotations

import ast
import csv
import gzip
import json
import math
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mise_au_point import marches_largeur as ml  # noqa: E402
from mise_au_point import modeles_fondation_prix as mfp  # noqa: E402

FB = Path("registre/forecastbench")
LOTS = ("2026-06-21", "2026-11-22")
CONTEXTE, MIN_POINTS, MIN_COUPLES, GRAINE, TIRAGES = 512, 30, 30, 20261211, 2000
SORTIE = Path("registre/modeles-fondation-series.json")


def series() -> dict[tuple[str, str], tuple[list[str], np.ndarray]]:
    d = defaultdict(dict)
    for r in csv.DictReader(gzip.open(FB / "series.csv.gz", "rt", encoding="utf-8")):
        d[(r["source"], r["id"])][r["jour"]] = float(r["valeur"])
    return {k: (sorted(v), np.array([v[j] for j in sorted(v)])) for k, v in d.items()}


def questions() -> list[dict]:
    issues = {}
    for f in sorted(FB.glob("resolutions-*.jsonl.gz")):
        lot = f.name[12:22]
        for l in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(l)
            if r.get("source") in ("fred", "dbnomics") and r.get("resolved") and r.get("resolved_to") in (0, 1, 0.0, 1.0):
                issues[(lot, r["id"], r["resolution_date"])] = int(r["resolved_to"])
    out = []
    for f in sorted(FB.glob("questions-*.jsonl.gz")):
        lot = f.name[10:20]
        if not (LOTS[0] <= lot <= LOTS[1]):
            continue
        for l in gzip.open(f, "rt", encoding="utf-8"):
            x = json.loads(l)
            if x.get("source") not in ("fred", "dbnomics"):
                continue
            cle = x["id"] if x["source"] == "fred" else x["url"]
            rds = x["resolution_dates"]  # liste déjà décodée dans certains lots, texte dans d'autres (plantage au chargement,
            for rd in (ast.literal_eval(rds) if isinstance(rds, str) else rds):  # avant tout calcul, 2026-12-11)
                y = issues.get((lot, x["id"], rd))
                if y is not None:
                    out.append({"lot": lot, "source": x["source"], "serie": cle, "gel": x["freeze_datetime"][:10],
                                "resolution": rd, "y": y})
    return out


def pas_jours(jours: list[str]) -> float:
    d = np.diff([date.fromisoformat(j).toordinal() for j in jours[-200:]])
    return float(np.median(d)) if len(d) else 1.0


def frequence(v: np.ndarray, k: int) -> float | None:
    if len(v) <= k or len(v) - k < MIN_COUPLES:
        return None
    return min(0.999, max(0.001, float(np.mean(v[k:] > v[:-k]))))


def tirer(D: list[tuple[str, float]]) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for s, d in D:
        par[s][0] += d
        par[s][1] += 1
    S_ = sorted(par)
    S, C = np.array([par[s][0] for s in S_]), np.array([par[s][1] for s in S_])
    rng = np.random.default_rng(GRAINE)
    t = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(S_), len(S_)) for _ in range(TIRAGES))])
    return {"questions": len(D), "series": len(S_), "delta": float(S.sum() / C.sum()),
            "ic": [float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5))], "p": float(np.mean(t >= 0))}


def principal() -> dict:
    t0 = time.time()
    SER = series()
    Q = questions()
    prep, ecartees = [], defaultdict(int)
    for q in Q:
        s = SER.get((q["source"], q["serie"]))
        if not s:
            ecartees["série absente"] += 1
            continue
        jours, v = s
        n = sum(1 for j in jours if j <= q["gel"])
        if n < MIN_POINTS:
            ecartees["historique trop court"] += 1
            continue
        pj = pas_jours(jours[:n])
        k = max(1, math.ceil((date.fromisoformat(q["resolution"]) - date.fromisoformat(jours[n - 1])).days / max(pj, 1e-9)))
        base = frequence(v[:n], k)
        if base is None:
            ecartees["moins de 30 couples"] += 1
            continue
        prep.append({**q, "n": n, "k": k, "base": base, "derniere": float(v[n - 1]),
                     "contexte": v[max(0, n - CONTEXTE):n]})
    print(f"{len(prep)} questions retenues ; écartées : {dict(ecartees)}", flush=True)
    M = mfp.charger_modeles()
    M.pop("ts_icl", None)                         # hors de cet essai (préenregistrement)
    for m, f in M.items():
        par_long = defaultdict(list)
        for i, q in enumerate(prep):
            par_long[len(q["contexte"])].append(i)
        for L, idx in par_long.items():
            for a in range(0, len(idx), 64):
                lot = idx[a:a + 64]
                H = max(prep[i]["k"] for i in lot)
                C = np.stack([prep[i]["contexte"] for i in lot])
                q_, niv = f(C, H)
                q_ = mfp.forme_bqn(q_, len(lot), H, len(niv))
                for b, i in enumerate(lot):
                    prep[i][m] = mfp.p_quantiles(q_[b, prep[i]["k"] - 1], niv, prep[i]["derniere"], True)
        print(f"{m} : {time.time() - t0:.0f} s", flush=True)
    R = {"preenregistrement": "preenregistrements/modeles-fondation-series.md", "questions": len(prep),
         "ecartees": dict(ecartees), "par_source": {s: sum(1 for q in prep if q["source"] == s) for s in ("fred", "dbnomics")},
         "brier_frequence": float(np.mean([(q["base"] - q["y"]) ** 2 for q in prep])), "concurrents": {}}
    for m in M:
        D = [(q["serie"], (q[m] - q["y"]) ** 2 - (q["base"] - q["y"]) ** 2) for q in prep]
        R["concurrents"][m] = {"brier": float(np.mean([(q[m] - q["y"]) ** 2 for q in prep])), **tirer(D)}
        for s in ("fred", "dbnomics"):
            sel = [(q[m] - q["y"]) ** 2 - (q["base"] - q["y"]) ** 2 for q in prep if q["source"] == s]
            R["concurrents"][m][f"delta_{s}"] = float(np.mean(sel)) if sel else None
    H = ml.holm({m: v["p"] for m, v in R["concurrents"].items()})
    for m, v in R["concurrents"].items():
        v["p_holm"] = H[m]
        v["bat_la_frequence"] = bool(v["delta"] < 0 and v["ic"][1] < 0 and H[m] < 0.05)
    gagnants = [m for m, v in R["concurrents"].items() if v["bat_la_frequence"]]
    R["verdict"] = ("candidat pour une base chiffrée des questions de séries (procédure habituelle) : " + ", ".join(gagnants)
                    if gagnants else "aucun modèle ne bat la fréquence passée : dossier fermé")
    R["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
