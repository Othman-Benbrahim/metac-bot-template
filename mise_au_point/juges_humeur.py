"""Essai préenregistré juges-humeur (preenregistrements/juges-humeur.md, validé le 2026-12-11 à 8 h 56 ; précisions
techniques écrites avant toute donnée). Une seule passe : registre/juges-humeur.json n'est jamais réécrit.

    uv run python mise_au_point/juges_humeur.py

Données : registre/juges-decisions.csv.gz, juges-meteo.csv.gz, juges-nfl.csv (collecte_juges_humeur.py, serveur).
"""
from __future__ import annotations

import csv
import gzip
import json
import os
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
REG = Path(os.environ.get("ALPHABET_REGISTRE", RACINE / "registre"))
GRAINE, TIRAGES, MIN_DECISIONS = 20261211, 2000, 50
SANS_HEURE_ETE = {"AZ", "HI", "PR", "MP", "GU", "VI"}
# ville du tribunal (EOIR, en capitales) et État → équipes NFL de l'agglomération (abréviations nflverse)
NFL_VILLES = [
    (("NEW YORK", "NY"), ("NYG", "NYJ")), (("NEWARK", "NJ"), ("NYG", "NYJ")), (("ELIZABETH", "NJ"), ("NYG", "NYJ")),
    (("BOSTON", "MA"), ("NE",)), (("PHILADELPHIA", "PA"), ("PHI",)), (("BALTIMORE", "MD"), ("BAL",)),
    (("ARLINGTON", "VA"), ("WAS",)), (("ANNANDALE", "VA"), ("WAS",)), (("STERLING", "VA"), ("WAS",)),
    (("HYATTSVILLE", "MD"), ("WAS",)), (("ATLANTA", "GA"), ("ATL",)), (("CHARLOTTE", "NC"), ("CAR",)),
    (("MIAMI", "FL"), ("MIA",)), (("KROME", "FL"), ("MIA",)), (("NEW ORLEANS", "LA"), ("NO",)),
    (("HOUSTON", "TX"), ("HOU",)), (("CONROE", "TX"), ("HOU",)), (("DALLAS", "TX"), ("DAL",)),
    (("FORT WORTH", "TX"), ("DAL",)), (("DENVER", "CO"), ("DEN",)), (("AURORA", "CO"), ("DEN",)),
    (("KANSAS CITY", "MO"), ("KC",)), (("CHICAGO", "IL"), ("CHI",)), (("DETROIT", "MI"), ("DET",)),
    (("CLEVELAND", "OH"), ("CLE",)), (("BUFFALO", "NY"), ("BUF",)), (("BATAVIA", "NY"), ("BUF",)),
    (("FORT SNELLING", "MN"), ("MIN",)), (("MINNEAPOLIS", "MN"), ("MIN",)), (("BLOOMINGTON", "MN"), ("MIN",)),
    (("SEATTLE", "WA"), ("SEA",)), (("TACOMA", "WA"), ("SEA",)), (("SAN FRANCISCO", "CA"), ("SF",)),
    (("CONCORD", "CA"), ("SF",)), (("LOS ANGELES", "CA"), ("LA", "LAC")), (("VAN NUYS", "CA"), ("LA", "LAC")),
    (("LAS VEGAS", "NV"), ("LV",)), (("PHOENIX", "AZ"), ("ARI",)), (("INDIANAPOLIS", "IN"), ("IND",)),
    (("NASHVILLE", "TN"), ("TEN",)),
]


def equipes(ville: str, etat: str) -> tuple[str, ...]:
    for (v, e), eq in NFL_VILLES:
        if e == etat and v in ville:
            return eq
    return ()


# ------------------------------------------------------------------ données
def decisions() -> list[dict]:
    with gzip.open(REG / "juges-decisions.csv.gz", "rt", encoding="utf-8") as f:
        D = [{"jour": r["jour"], "juge": r["juge"], "ville": r["ville"], "etat": r["etat"], "y": int(r["accorde"])}
             for r in csv.DictReader(f)]
    n = defaultdict(int)
    for d in D:
        n[d["juge"]] += 1
    D = [d for d in D if n[d["juge"]] >= MIN_DECISIONS]
    moy = defaultdict(lambda: [0, 0])
    for d in D:
        moy[d["juge"]][0] += d["y"]
        moy[d["juge"]][1] += 1
    for d in D:
        s, c = moy[d["juge"]]
        d["yc"] = d["y"] - s / c                     # comparaison à l'intérieur du juge
        d["bloc"] = f"{d['juge']}|{d['jour'][:7]}"
    return D


def ecarts_chaleur() -> dict[tuple[str, str, str], float]:
    """(ville, état, jour) → température maximale du jour moins la moyenne des mêmes dates (± 7 jours) de 2010-2019."""
    T = defaultdict(dict)
    with gzip.open(REG / "juges-meteo.csv.gz", "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            T[(r["ville"], r["etat"])][r["jour"]] = float(r["tmax"])
    out = {}
    for k, serie in T.items():
        par_jda = defaultdict(list)
        for j, x in serie.items():
            if j < "2020-01-01":
                par_jda[min(date.fromisoformat(j).timetuple().tm_yday, 365)].append(x)
        base = {}
        for n in range(1, 366):
            vals = [v for dn in range(-7, 8) for v in par_jda.get((n - 1 + dn) % 365 + 1, [])]
            if vals:
                base[n] = sum(vals) / len(vals)
        for j, x in serie.items():
            if j >= "2020-01-01":
                n = min(date.fromisoformat(j).timetuple().tm_yday, 365)
                if n in base:
                    out[(k[0], k[1], j)] = x - base[n]
    return out


# ------------------------------------------------------------------ statistique
def tirages(blocs: dict[str, np.ndarray], stat) -> np.ndarray:
    """Tirages par blocs « juge × mois » ; chaque bloc porte des sommes, stat(sommes totales) → statistique."""
    cles = sorted(blocs)
    A = np.array([blocs[c] for c in cles])
    rng = np.random.default_rng(GRAINE)
    return np.array([stat(A[rng.integers(0, len(cles), len(cles))].sum(axis=0)) for _ in range(TIRAGES)])


def p_negatif(tir: np.ndarray) -> float:
    return float(np.mean(tir >= 0))


def diff_groupes(D: list[dict], groupe, temoin) -> dict:
    blocs = defaultdict(lambda: np.zeros(4))
    for d in D:
        if groupe(d):
            blocs[d["bloc"]] += (d["yc"], 1, 0, 0)
        elif temoin(d):
            blocs[d["bloc"]] += (0, 0, d["yc"], 1)
    S = sum(blocs.values())

    def stat(s):
        return s[0] / max(s[1], 1) - s[2] / max(s[3], 1)
    tir = tirages(blocs, stat)
    return {"effet_points": round(100 * stat(S), 3), "ic_points": [round(100 * x, 3) for x in np.percentile(tir, [2.5, 97.5])],
            "p": p_negatif(tir), "decisions_groupe": int(S[1]), "decisions_temoin": int(S[3])}


# ------------------------------------------------------------------ J1, J2, J3
def j1_chaleur(D: list[dict]) -> dict:
    E = ecarts_chaleur()
    X = [(d, E[(d["ville"], d["etat"], d["jour"])]) for d in D if (d["ville"], d["etat"], d["jour"]) in E]
    mx = defaultdict(lambda: [0.0, 0])
    for d, x in X:
        mx[d["juge"]][0] += x
        mx[d["juge"]][1] += 1
    blocs = defaultdict(lambda: np.zeros(2))
    for d, x in X:
        xc = x - mx[d["juge"]][0] / mx[d["juge"]][1]
        blocs[d["bloc"]] += (xc * d["yc"], xc * xc)
    S = sum(blocs.values())
    tir = tirages(blocs, lambda s: s[0] / s[1])
    return {"pente_points_par_degre": round(100 * S[0] / S[1], 4),
            "ic": [round(100 * x, 4) for x in np.percentile(tir, [2.5, 97.5])], "p": p_negatif(tir),
            "decisions": len(X), "villes": len({(d["ville"], d["etat"]) for d, _ in X})}


def lundis_heure_ete() -> set[str]:
    out = set()
    for a in range(2020, 2026):
        d = date(a, 3, 1)
        d += timedelta(days=(6 - d.weekday()) % 7)     # premier dimanche de mars
        out.add((d + timedelta(days=8)).isoformat())   # lundi qui suit le deuxième dimanche
    return out


def j2_sommeil(D: list[dict]) -> dict:
    L = lundis_heure_ete()
    E = [d for d in D if d["etat"] not in SANS_HEURE_ETE]
    r = diff_groupes(E, lambda d: d["jour"] in L,
                     lambda d: date.fromisoformat(d["jour"]).weekday() == 0 and d["jour"] not in L)
    r["lundis"] = sorted(L)
    return r


def lendemains_nfl() -> dict[tuple[str, str], dict[str, str]]:
    """(ville, état) → {premier jour de semaine après un match : « defaite » | « victoire »} ; résultats mêlés écartés."""
    R = defaultdict(list)
    for r in csv.DictReader(open(REG / "juges-nfl.csv", encoding="utf-8")):
        R[r["equipe"]].append((r["jour"], r["resultat"]))
    out = {}
    for (v, e), eq in NFL_VILLES:
        par_jour = defaultdict(set)
        for t in eq:
            for j, res in R.get(t, []):
                d = date.fromisoformat(j) + timedelta(days=1)
                while d.weekday() > 4:
                    d += timedelta(days=1)
                par_jour[d.isoformat()].add(res)
        out[(v, e)] = {j: next(iter(s)) for j, s in par_jour.items() if len(s) == 1 and s != {"nul"}}
    return out


def j3_sport(D: list[dict]) -> dict:
    N = lendemains_nfl()

    def res(d):
        for (v, e), eq in NFL_VILLES:
            if e == d["etat"] and v in d["ville"]:
                return N[(v, e)].get(d["jour"])
        return None
    for d in D:
        d["nfl"] = res(d)
    return diff_groupes(D, lambda d: d["nfl"] == "defaite", lambda d: d["nfl"] == "victoire")


def holm(ps: dict[str, float]) -> dict[str, float]:
    ordre = sorted(ps, key=ps.get)
    m, out, cumul = len(ordre), {}, 0.0
    for k, b in enumerate(ordre):
        cumul = max(cumul, min(1.0, (m - k) * ps[b]))
        out[b] = round(cumul, 4)
    return out


def calculer() -> dict:
    D = decisions()
    E = {"J1_chaleur": j1_chaleur(D), "J2_sommeil_heure_ete": j2_sommeil(D), "J3_defaite_nfl": j3_sport(D)}
    H = holm({k: v["p"] for k, v in E.items()})
    for k, v in E.items():
        eff = v.get("pente_points_par_degre", v.get("effet_points"))
        v["p_holm"] = H[k]
        v["tient"] = bool(eff < 0 and H[k] < 0.05)
    return {"preenregistrement": "preenregistrements/juges-humeur.md", "decisions": len(D),
            "juges": len({d["juge"] for d in D}), "part_accordee": round(sum(d["y"] for d in D) / len(D), 4),
            "au_critere": E}


def ecrire(R: dict) -> None:
    f = REG / "juges-humeur.json"
    if f.exists():
        raise SystemExit("registre/juges-humeur.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    R = calculer()
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(R)
    print(json.dumps(R, ensure_ascii=False, indent=1))
