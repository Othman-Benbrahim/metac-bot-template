"""Essai préenregistré « marches-matriochka » (preenregistrements/marches-matriochka.md, validé le 2026-12-10 à 22 h 38).

Référence R : la brique des seuils de prix en service (loi de Student des sept actifs jusqu'à 120 jours, loi normale
sinon). Bras : C1 correction de continuité (Broadie, Glasserman et Kou, 1997) ; C2 = C1 + recalage global ; C3 = C1 +
recalage en couches emboîtées (tous actifs → famille → actif → forme × horizon), chaque couche gardée seulement si elle
bat la couche du dessus sur 2021-2022.

    uv run python mise_au_point/marches_matriochka.py confirmation-a   # une seule passe (actifs neufs)
    uv run python mise_au_point/marches_matriochka.py confirmation-b   # lecture unique, pas avant le 2027-03-31
    uv run python mise_au_point/marches_matriochka.py reglage          # réglage et choix des couches seulement
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
from scipy import optimize, stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marches_largeur as ml  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
SORTIE_A = RACINE / "registre" / "marches-matriochka-a.json"
SORTIE_B = RACINE / "registre" / "marches-matriochka-b.json"
REGLAGE = RACINE / "registre" / "marches-matriochka-reglage.json"
BGK = 0.5826
FAMILLES = {"SP500": "indices", "NASDAQCOM": "indices", "DJIA": "indices", "NIKKEI225": "indices",
            "CBBTCUSD": "crypto", "CBETHUSD": "crypto", "CBLTCUSD": "crypto", "CBBCHUSD": "crypto",
            "DCOILBRENTEU": "energie", "DCOILWTICO": "energie", "DHHNGSP": "energie",
            "DEXUSEU": None, "DEXJPUS": None, "DEXUSUK": None, "DEXCAUS": None, "DEXSZUS": None}
PAR_AN = {s: 365 if FAMILLES[s] == "crypto" else 252 for s in FAMILLES}
ANCIENS = ("SP500", "NASDAQCOM", "DJIA", "CBBTCUSD", "CBETHUSD", "DCOILBRENTEU", "DCOILWTICO")
NEUFS = ("NIKKEI225", "CBLTCUSD", "CBBCHUSD", "DHHNGSP", "DEXUSEU", "DEXJPUS", "DEXUSUK", "DEXCAUS", "DEXSZUS")
NU_V2 = {"SP500": {7: 5.4, 30: 6.4, 90: 5.4}, "NASDAQCOM": {7: 6.8, 30: 8.0, 90: 12.0}, "DJIA": {7: 5.2, 30: 6.0, 90: 4.2},
         "CBBTCUSD": {7: 4.6, 30: 5.0, 90: 4.4}, "CBETHUSD": {7: 4.4, 30: 5.4, 90: 5.0},
         "DCOILBRENTEU": {7: 7.8, 30: 6.6, 90: 4.4}, "DCOILWTICO": {7: 7.4, 30: 5.8, 90: 4.2}}   # seuils_prix.NU_V2
DEPART_B = "2026-12-14"
LECTURE_B = "2027-03-31"
BRAS = ("R", "C1", "C2", "C3")


# ---------------------------------------------------------------- probabilités de base
def proba_base(forme: str, x: float, s: float, s_jour: float, nu: float | None, continuite: bool) -> float:
    cdf = stats.norm.cdf if nu is None else (lambda z: ml.t_unitaire_cdf(z, nu))
    if forme == "touche" and continuite:
        x = x + math.copysign(BGK * s_jour, x)
    return ml.prob(forme, x, 0.0, s, cdf)


def logit(p: float) -> float:
    p = ml.borne(p)
    return math.log(p / (1 - p))


def recaler(p: float, ab: tuple[float, float]) -> float:
    a, b = ab
    return 1 / (1 + math.exp(-(a + b * logit(p))))


def ajuster_ab(qs: list[dict]) -> tuple[float, float]:
    """a, b par maximum de vraisemblance sur les probabilités C1."""
    if len(qs) < 20:
        return (0.0, 1.0)
    L = np.array([logit(q["c1"]) for q in qs])
    Y = np.array([q["y"] for q in qs])

    def nll(th):
        z = th[0] + th[1] * L
        return float(np.sum(np.logaddexp(0, z) - Y * z))
    r = optimize.minimize(nll, (0.0, 1.0), method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-9, "maxiter": 2000})
    return float(r.x[0]), float(r.x[1])


# ---------------------------------------------------------------- questions
def questions(serie: str, jours: list[str], s: np.ndarray, debut: str, fin_max: str, depart_min: str = "0000",
              depart_max: str = "9999") -> list[dict]:
    """Questions fabriquées (même grille que marches-largeur), avec les probabilités R et C1."""
    N = PAR_AN[serie]
    r = np.diff(np.log(s))
    out = []
    for i in range(ml.CHAUFFE + 1, len(jours), ml.PAS_DEPART):
        d = jours[i]
        if d < max(debut, depart_min) or d > depart_max:
            continue
        sig = float(np.std(r[i - 30:i], ddof=1)) * math.sqrt(N)
        s_jour = sig / math.sqrt(N)
        for h in ml.HORIZONS:
            o = ml.issues(jours, s, i, h)
            if not o or o["fin"] > fin_max:
                continue
            st = sig * math.sqrt(h / 365)
            nu = NU_V2.get(serie, {}).get(h) if h <= 120 else None
            s0 = float(s[i])
            for sgn in (1, -1):
                for ec in ml.ECARTS:
                    k = s0 * (1 + sgn * ec)
                    x = math.log(k / s0)
                    for forme in ("date", "touche"):
                        if forme == "date":
                            y = int(o["s_fin"] > k) if sgn > 0 else int(o["s_fin"] < k)
                        else:
                            y = int(o["max"] >= k) if sgn > 0 else int(o["min"] <= k)
                        out.append({"actif": serie, "famille": FAMILLES[serie], "depart": d, "mois": d[:7],
                                    "fin": o["fin"], "h": h, "forme": forme, "y": y,
                                    "r": proba_base(forme, x, st, s_jour, nu, False),
                                    "c1": proba_base(forme, x, st, s_jour, nu, True)})
    return out


# ---------------------------------------------------------------- couches
def cle(q: dict, niveau: int) -> tuple:
    return (("tous",), ("tous", q["famille"]), ("tous", q["famille"], q["actif"]),
            ("tous", q["famille"], q["actif"], q["forme"], q["h"]))[niveau]


def delta_bloc(qs: list[dict], p_enfant, p_parent) -> dict:
    """Écart de perte enfant − parent, intervalle à 95 % par blocs mensuels."""
    par = defaultdict(lambda: [0.0, 0])
    for q in qs:
        par[q["mois"]][0] += ml.perte(p_enfant(q), q["y"]) - ml.perte(p_parent(q), q["y"])
        par[q["mois"]][1] += 1
    mois = sorted(par)
    S = np.array([par[m][0] for m in mois])
    C = np.array([par[m][1] for m in mois])
    rng = np.random.default_rng(ml.GRAINE)
    t = np.array([S[idx].sum() / C[idx].sum() for idx in (rng.integers(0, len(mois), len(mois)) for _ in range(ml.TIRAGES))])
    lo, hi = np.percentile(t, [2.5, 97.5])
    return {"delta": round(float(S.sum() / C.sum()), 5), "ic": [round(float(lo), 5), round(float(hi), 5)], "n": int(C.sum())}


def choisir_couches(reg: list[dict], sel: list[dict]) -> dict:
    """Matriochka : du haut vers le bas, une couche n'est gardée que si elle bat la couche du dessus sur `sel`."""
    params = {("tous",): ajuster_ab(reg)}
    journal = []
    gardees = {("tous",)}
    for niveau in (1, 2, 3):
        g_reg, g_sel = defaultdict(list), defaultdict(list)
        for q in reg:
            if q["famille"] is not None:
                g_reg[cle(q, niveau)].append(q)
        for q in sel:
            if q["famille"] is not None:
                g_sel[cle(q, niveau)].append(q)
        for k in sorted(g_reg, key=str):
            parent = k[:-1] if niveau < 3 else k[:3]
            if niveau == 3:
                parent = k[:3]
            if parent not in gardees or not g_sel.get(k):
                continue
            ab = ajuster_ab(g_reg[k])
            d = delta_bloc(g_sel[k], lambda q, ab=ab: recaler(q["c1"], ab), lambda q, p=parent: recaler(q["c1"], params[p]))
            garde = d["ic"][1] < 0
            journal.append({"couche": "/".join(map(str, k)), **d, "gardee": garde})
            if garde:
                params[k] = ab
                gardees.add(k)
    return {"gardees": gardees, "journal": journal}


def ab_de(q: dict, params: dict) -> tuple[float, float]:
    """Paramètres de la couche gardée la plus profonde qui contient la question."""
    for niveau in (3, 2, 1, 0):
        if q["famille"] is None and niveau > 0:
            continue
        k = cle(q, niveau)
        if k in params:
            return params[k]
    return (0.0, 1.0)


def regler(series: dict) -> dict:
    reg, sel = [], []
    for s in ANCIENS:
        if s in series:
            reg += questions(s, *series[s], "2015-01-01", "2020-12-31", depart_max="2020-12-31")
            sel += questions(s, *series[s], "2021-01-01", "2022-12-31", depart_min="2021-01-01", depart_max="2022-12-31")
    choix = choisir_couches(reg, sel)
    # découpage figé, corrections réglées à nouveau sur toute la période 2015-2022
    tout = reg + sel
    params = {}
    for k in choix["gardees"]:
        n = len(k) - 1
        groupe = [q for q in tout if (q["famille"] is not None or n == 0) and cle(q, n if n < 3 else 3) == k]
        params[k] = ajuster_ab(groupe)
    glob = ajuster_ab(tout)
    return {"params": params, "global": glob, "journal": choix["journal"], "n_reglage": len(reg), "n_choix": len(sel)}


def appliquer(qs: list[dict], R: dict) -> None:
    for q in qs:
        q["p"] = {"R": q["r"], "C1": q["c1"], "C2": recaler(q["c1"], R["global"]), "C3": recaler(q["c1"], ab_de(q, R["params"]))}


def mesurer(qs: list[dict]) -> dict:
    for q in qs:
        q["p"]["B0"] = q["p"]["R"]          # marches_largeur.bootstrap compare à « B0 »
    bs = {b: ml.bootstrap(qs, b) for b in BRAS[1:]}
    ph = ml.holm({b: v["p"] for b, v in bs.items()})
    noms = {"C1": "Correction de continuité", "C2": "Continuité + recalage global", "C3": "Continuité + recalage en matriochka"}
    pertes = {b: round(sum(ml.perte(q["p"][b], q["y"]) for q in qs) / len(qs), 5) for b in BRAS}
    par_actif = defaultdict(list)
    for q in qs:
        par_actif[q["actif"]].append(q)
    return {"questions": len(qs), "mois": len({q["mois"] for q in qs}), "pertes": pertes,
            "bras": [{"id": b, "nom": noms[b], **bs[b], "p_holm": ph[b], "gagne": ph[b] < 0.05 and bs[b]["delta"] < 0}
                     for b in BRAS[1:]],
            "par_actif": {a: {b: round(sum(ml.perte(q["p"][b], q["y"]) - ml.perte(q["p"]["R"], q["y"]) for q in v) / len(v), 5)
                              for b in BRAS[1:]} for a, v in sorted(par_actif.items())},
            "calibration_touche": {b: ml.calibration([q for q in qs if q["forme"] == "touche"], b) for b in ("R", "C3")}}


def lire() -> dict:
    cours = ml.lire_cours()   # ne lit que ml.ACTIFS : on relit tout ici
    import csv
    s = defaultdict(list)
    for r in csv.DictReader(ml.FRED.open(encoding="utf-8")):
        if r["serie"] in FAMILLES:
            try:
                v = float(r["valeur"])
            except (TypeError, ValueError):
                continue
            if v > 0:
                s[r["serie"]].append((r["jour"], v))
    del cours
    return {k: ([j for j, _ in sorted(v)], np.array([x for _, x in sorted(v)])) for k, v in s.items()}


def sortie(R: dict) -> dict:
    return {"journal_couches": R["journal"], "couches_gardees": sorted("/".join(map(str, k)) for k in R["params"]),
            "global": R["global"], "n_reglage": R["n_reglage"], "n_choix": R["n_choix"]}


def principal(mode: str) -> dict:
    series = lire()
    R = regler(series)
    base = {"preenregistrement": "preenregistrements/marches-matriochka.md",
            "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "reglage": sortie(R)}
    if mode == "reglage":
        REGLAGE.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
        return base
    if mode == "confirmation-a":
        manquants = [s for s in NEUFS if s not in series]
        qs = []
        for s in NEUFS:
            if s in series:
                qs += questions(s, *series[s], "2016-01-01", "9999-12-31")
        appliquer(qs, R)
        res = {**base, "confirmation": "A, actifs neufs", "actifs_manquants": manquants, **mesurer(qs)}
        SORTIE_A.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return res
    if mode == "confirmation-b":
        if date.today().isoformat() < LECTURE_B:
            raise SystemExit(f"lecture B prévue le {LECTURE_B}, pas avant")
        qs = []
        for s in ANCIENS:
            if s in series:
                qs += questions(s, *series[s], DEPART_B, LECTURE_B, depart_min=DEPART_B)
        appliquer(qs, R)
        res = {**base, "confirmation": "B, sept actifs en avant", **mesurer(qs)}
        SORTIE_B.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return res
    raise SystemExit(__doc__)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "confirmation-a" and SORTIE_A.exists():
        raise SystemExit("registre/marches-matriochka-a.json existe déjà : une seule passe (préenregistrement).")
    if mode == "confirmation-b" and SORTIE_B.exists():
        raise SystemExit("registre/marches-matriochka-b.json existe déjà : une seule lecture (préenregistrement).")
    r = principal(mode)
    print(json.dumps({k: r[k] for k in r if k in ("reglage", "bras", "questions", "actifs_manquants")}, ensure_ascii=False, indent=1)[:4000])
