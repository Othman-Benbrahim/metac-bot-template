"""Essai préenregistré « marches-seance » (preenregistrements/marches-seance.md, validé le 2026-12-11 à 1 h 00).

Questions « atteint avant » fabriquées à partir des bougies quotidiennes Coinbase (registre/coinbase-ohlc.csv), jugées
au plus haut (seuil au-dessus) ou au plus bas (seuil au-dessous) de chaque journée. Référence R = la brique en service
pour ces questions ; D1 volatilité de Parkinson ; D2 R + recalage global ; D3 R + recalage en matriochka.

    uv run python mise_au_point/marches_seance.py epreuve     # une seule passe
    uv run python mise_au_point/marches_seance.py reglage     # réglage et choix des couches seulement
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marches_largeur as ml  # noqa: E402
import marches_matriochka as mm  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
OHLC = RACINE / "registre" / "coinbase-ohlc.csv"
SORTIE = RACINE / "registre" / "marches-seance.json"
PRODUITS = {"BTC-USD": "CBBTCUSD", "ETH-USD": "CBETHUSD", "LTC-USD": None, "BCH-USD": None}
N = 365
BRAS = ("R", "D1", "D2", "D3")
CLOTURE = re.compile(r"\b(close[sd]?|closing|settle[sd]?|settlement)\b", re.I)


def lire(f: Path = OHLC) -> dict:
    s = defaultdict(list)
    for r in csv.DictReader(f.open(encoding="utf-8")):
        try:
            h, b, c = float(r["haut"]), float(r["bas"]), float(r["cloture"])
        except (TypeError, ValueError):
            continue
        if h > 0 and b > 0 and c > 0 and h >= b:
            s[r["produit"]].append((r["jour"], h, b, c))
    out = {}
    for p, v in s.items():
        v.sort()
        out[p] = {"jours": [x[0] for x in v], "haut": np.array([x[1] for x in v]), "bas": np.array([x[2] for x in v]),
                  "cloture": np.array([x[3] for x in v])}
    return out


def vols(d: dict, i: int) -> tuple[float, float]:
    """(volatilité des 30 dernières clôtures, volatilité de Parkinson des 30 dernières journées), annualisées, jusqu'au
    jour i inclus."""
    c = d["cloture"]
    r = np.diff(np.log(c[i - 30:i + 1]))
    s_cl = float(np.std(r, ddof=1)) * math.sqrt(N)
    hl = np.log(d["haut"][i - 29:i + 1] / d["bas"][i - 29:i + 1])
    s_pk = math.sqrt(float(np.mean(hl ** 2)) / (4 * math.log(2))) * math.sqrt(N)
    return s_cl, s_pk


def p_touche(x: float, sig: float, h: int, nu: float | None) -> float:
    cdf = stats.norm.cdf if nu is None else (lambda z: ml.t_unitaire_cdf(z, nu))
    return ml.prob("touche", x, 0.0, sig * math.sqrt(h / 365), cdf)


def nu_de(produit: str, h: float) -> float | None:
    serie = PRODUITS[produit]
    if not serie or h > 120:
        return None
    t = mm.NU_V2[serie]
    return t[min(t, key=lambda k: abs(k - h))]


def questions(produit: str, d: dict, depart_min: str, depart_max: str, fin_max: str) -> list[dict]:
    jours = d["jours"]
    out = []
    for i in range(ml.CHAUFFE + 1, len(jours), ml.PAS_DEPART):
        dep = jours[i]
        if dep < depart_min or dep > depart_max:
            continue
        s_cl, s_pk = vols(d, i)
        s0 = float(d["cloture"][i])
        for h in ml.HORIZONS:
            fin = ml.plus(dep, h)
            if fin > fin_max or fin > jours[-1]:
                continue
            j = bisect.bisect_right(jours, fin) - 1
            if j <= i:
                continue
            hmax = float(d["haut"][i + 1:j + 1].max())
            bmin = float(d["bas"][i + 1:j + 1].min())
            nu = nu_de(produit, h)
            for sgn in (1, -1):
                for ec in ml.ECARTS:
                    k = s0 * (1 + sgn * ec)
                    x = math.log(k / s0)
                    y = int(hmax >= k) if sgn > 0 else int(bmin <= k)
                    out.append({"actif": produit, "famille": "crypto", "depart": dep, "mois": dep[:7], "h": h,
                                "forme": "touche", "y": y, "c1": p_touche(x, s_cl, h, nu), "d1": p_touche(x, s_pk, h, nu)})
    return out


def cle(q: dict, niveau: int) -> tuple:
    return (("tous",), ("tous", q["actif"]), ("tous", q["actif"], q["h"]))[niveau]


def choisir(reg: list[dict], sel: list[dict]) -> dict:
    params = {("tous",): mm.ajuster_ab(reg)}
    journal = []
    for niveau in (1, 2):
        g_reg, g_sel = defaultdict(list), defaultdict(list)
        for q in reg:
            g_reg[cle(q, niveau)].append(q)
        for q in sel:
            g_sel[cle(q, niveau)].append(q)
        for k in sorted(g_reg, key=str):
            parent = k[:-1]
            if parent not in params or not g_sel.get(k):
                continue
            ab = mm.ajuster_ab(g_reg[k])
            dlt = mm.delta_bloc(g_sel[k], lambda q, ab=ab: mm.recaler(q["c1"], ab),
                                lambda q, p=parent: mm.recaler(q["c1"], params[p]))
            garde = dlt["ic"][1] < 0
            journal.append({"couche": "/".join(map(str, k)), **dlt, "gardee": garde})
            if garde:
                params[k] = ab
    return {"gardees": set(params), "journal": journal}


def regler(series: dict) -> dict:
    reg, sel = [], []
    for p, d in series.items():
        reg += questions(p, d, "0000", "2020-12-31", "2020-12-31")
        sel += questions(p, d, "2021-01-01", "2022-12-31", "2022-12-31")
    ch = choisir(reg, sel)
    tout = reg + sel
    params = {k: mm.ajuster_ab([q for q in tout if cle(q, len(k) - 1) == k]) for k in ch["gardees"]}
    return {"params": params, "global": mm.ajuster_ab(tout), "journal": ch["journal"], "n_reglage": len(reg), "n_choix": len(sel)}


def ab_de(q: dict, params: dict):
    for n in (2, 1, 0):
        if cle(q, n) in params:
            return params[cle(q, n)]
    return (0.0, 1.0)


def appliquer(qs: list[dict], R: dict) -> None:
    for q in qs:
        q["p"] = {"R": q["c1"], "B0": q["c1"], "D1": q["d1"], "D2": mm.recaler(q["c1"], R["global"]),
                  "D3": mm.recaler(q["c1"], ab_de(q, R["params"]))}


def mesurer(qs: list[dict]) -> dict:
    bs = {b: ml.bootstrap(qs, b) for b in BRAS[1:]}
    ph = ml.holm({b: v["p"] for b, v in bs.items()})
    noms = {"D1": "Volatilité de séance (Parkinson)", "D2": "Recalage global", "D3": "Recalage en matriochka"}
    g = defaultdict(list)
    for q in qs:
        g[(q["actif"], q["h"])].append(q)
    return {"questions": len(qs), "mois": len({q["mois"] for q in qs}),
            "pertes": {b: round(sum(ml.perte(q["p"][b], q["y"]) for q in qs) / len(qs), 5) for b in BRAS},
            "part_oui": round(sum(q["y"] for q in qs) / len(qs), 4),
            "p_moyennes": {b: round(sum(ml.borne(q["p"][b]) for q in qs) / len(qs), 4) for b in BRAS},
            "bras": [{"id": b, "nom": noms[b], **bs[b], "p_holm": ph[b], "gagne": ph[b] < 0.05 and bs[b]["delta"] < 0}
                     for b in BRAS[1:]],
            "par_actif_horizon": {f"{a} {h} j": {b: round(sum(ml.perte(q["p"][b], q["y"]) - ml.perte(q["p"]["R"], q["y"])
                                                             for q in v) / len(v), 5) for b in BRAS[1:]}
                                  for (a, h), v in sorted(g.items())},
            "calibration": {b: ml.calibration(qs, b) for b in ("R", "D1", "D3")}}


def vraies(series: dict, R: dict) -> dict:
    """Vérification secondaire, descriptive : vraies questions « atteint avant » du calibrage d'origine."""
    sys.path.insert(0, str(RACINE))
    import seuils_prix_essai as spe
    inv = {v: k for k, v in PRODUITS.items() if v}
    lignes = []
    for q in spe.questions():
        p = inv.get(q["actif"])
        if not p or q["type"] != "touche" or CLOTURE.search(q.get("titre", "")) or p not in series:
            continue
        d = series[p]
        i = bisect.bisect_left(d["jours"], q["jeu"]) - 1
        if i < ml.CHAUFFE + 1:
            continue
        hd = max(1, (date.fromisoformat(q["fin"]) - date.fromisoformat(q["jeu"])).days)
        s_cl, s_pk = vols(d, i)
        x = math.log(q["k"] / float(d["cloture"][i]))
        if x == 0:
            continue
        nu = nu_de(p, hd)
        c1 = p_touche(x, s_cl, hd, nu)
        hr = min(ml.HORIZONS, key=lambda h: abs(h - hd))
        qq = {"actif": p, "h": hr, "c1": c1}
        lignes.append({"y": q["y"], "p": {"R": c1, "D1": p_touche(x, s_pk, hd, nu), "D2": mm.recaler(c1, R["global"]),
                                           "D3": mm.recaler(c1, ab_de(qq, R["params"]))}})
    if not lignes:
        return {"n": 0}
    return {"n": len(lignes), "part_oui": round(sum(l["y"] for l in lignes) / len(lignes), 4),
            "p_moyennes": {b: round(sum(l["p"][b] for l in lignes) / len(lignes), 4) for b in BRAS},
            "pertes": {b: round(sum(ml.perte(l["p"][b], l["y"]) for l in lignes) / len(lignes), 5) for b in BRAS}}


def principal(mode: str) -> dict:
    series = lire()
    R = regler(series)
    base = {"preenregistrement": "preenregistrements/marches-seance.md",
            "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "reglage": {"journal_couches": R["journal"], "couches_gardees": sorted("/".join(map(str, k)) for k in R["params"]),
                        "global": R["global"], "n_reglage": R["n_reglage"], "n_choix": R["n_choix"]}}
    if mode == "reglage":
        return base
    if mode != "epreuve":
        raise SystemExit(__doc__)
    qs = []
    for p, d in series.items():
        qs += questions(p, d, "2023-01-01", "9999-12-31", "9999-12-31")
    appliquer(qs, R)
    res = {**base, **mesurer(qs), "verification_secondaire_vraies_questions": vraies(series, R)}
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "epreuve" and SORTIE.exists():
        raise SystemExit("registre/marches-seance.json existe déjà : une seule passe (préenregistrement).")
    r = principal(mode)
    print(json.dumps({k: r[k] for k in r if k in ("reglage", "bras", "questions", "pertes", "part_oui", "p_moyennes",
                                                  "verification_secondaire_vraies_questions")}, ensure_ascii=False, indent=1)[:5000])
