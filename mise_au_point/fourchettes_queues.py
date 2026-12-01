"""Fourchettes de prix : contrôle des queues et bras Student (preenregistrements/fourchettes-queues-epaisses.md).

Mêmes actifs et ancrages que fourchettes_essai.py. Pour chaque ancrage : rang (PIT) de la clôture réelle, couvertures
80 % et 60 %, log-densité prédictive du log-rendement réalisé, pour le log-normal en service et pour une loi de Student
de même variance (ν estimé avant l'ancrage). Un seul passage.

    python mise_au_point/fourchettes_queues.py [--actions]
Sortie : registre/mise-au-point/fourchettes-queues[-actions].json
"""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seuils_prix as sp
from scipy import stats

ACTIONS = "--actions" in sys.argv
SORTIE = Path("registre") / "mise-au-point" / ("fourchettes-queues-actions.json" if ACTIONS else "fourchettes-queues.json")
ACTIFS = list(sp.ACTIONS) if ACTIONS else ["CBBTCUSD", "CBETHUSD", "DCOILBRENTEU", "NASDAQCOM", "SP500", "DJIA"]
GRAINE = 20261201
FENETRE_KURTOSIS = 500
NU_MIN, NU_MAX = 4.0, 60.0


def nu_echeance(prix_avant: list[float], n_jours: float) -> float:
    """ν de la loi de Student du log-rendement à l'échéance, d'après la kurtosis des rendements quotidiens passés."""
    p = [v for v in prix_avant[-FENETRE_KURTOSIS - 1:] if v > 0]
    r = [math.log(b / a) for a, b in zip(p[:-1], p[1:])]
    if len(r) < 100:
        return NU_MAX
    k = float(stats.kurtosis(r, fisher=True, bias=False))
    if k <= 0:
        return NU_MAX
    return min(NU_MAX, max(NU_MIN, 4.0 + 6.0 * n_jours / k))


def bilan(lignes: list[dict], bras: str) -> dict:
    n = len(lignes)
    if not n:
        return {"n": 0}
    pit = [l[f"pit_{bras}"] for l in lignes]
    return {"n": n,
            "couverture_80": round(sum(0.1 <= u <= 0.9 for u in pit) / n, 4),
            "couverture_60": round(sum(0.2 <= u <= 0.8 for u in pit) / n, 4),
            "sous_0_1": round(sum(u < 0.1 for u in pit) / n, 4),
            "au_dessus_0_9": round(sum(u > 0.9 for u in pit) / n, 4),
            "rang_moyen": round(sum(pit) / n, 4),
            "log_densite_moyenne": round(sum(l[f"ld_{bras}"] for l in lignes) / n, 5)}


def principal() -> int:
    par_actif: dict[str, dict[int, list[dict]]] = {}
    for a in ACTIFS:
        pts = sp.points(a)
        if len(pts) < 60:
            continue
        jours = [j for j, _ in pts]
        idx = dict(pts)
        jpa = sp.ACTIFS[a][1] if a in sp.ACTIFS else 252
        par_actif[a] = {7: [], 14: []}
        d = date.fromisoformat(max(jours[31], "2018-01-01"))
        fin_serie = date.fromisoformat(jours[-1])
        while d + timedelta(days=15) <= fin_serie:
            e = sp.etat(a, d.isoformat(), 30)
            if e:
                s0, sig = e
                avant = [v for j, v in pts if j < d.isoformat()]
                for h in (7, 14):
                    cible = (d + timedelta(days=h)).isoformat()
                    reel = next((idx[x] for x in jours if x >= cible), None)
                    if reel is None or reel <= 0:
                        continue
                    t = max(h / 365, 1 / 365)
                    y = math.log(reel / s0)
                    sd = sig * math.sqrt(t)
                    nu = nu_echeance(avant, h * jpa / 365)
                    ech = sd * math.sqrt((nu - 2) / nu)
                    par_actif[a][h].append({
                        "pit_normal": float(stats.norm.cdf(y, 0, sd)), "ld_normal": float(stats.norm.logpdf(y, 0, sd)),
                        "pit_student": float(stats.t.cdf(y, nu, 0, ech)),
                        "ld_student": float(stats.t.logpdf(y, nu, 0, ech)), "nu": nu})
            d += timedelta(days=7)
    res: dict = {"preenregistrement": "preenregistrements/fourchettes-queues-epaisses.md", "actifs": {}, "ensemble": {}}
    for a, ph in par_actif.items():
        res["actifs"][a] = {f"{h} j": {b: bilan(l, b) for b in ("normal", "student")} for h, l in ph.items()}
    rnd = random.Random(GRAINE)
    critere = True
    for h in (7, 14):
        tout = [l for ph in par_actif.values() for l in ph[h]]
        r = {b: bilan(tout, b) for b in ("normal", "student")}
        r["nu_median"] = sorted(l["nu"] for l in tout)[len(tout) // 2] if tout else None
        # différence de log-densité, bootstrap par blocs d'actif
        diffs = {a: [l["ld_student"] - l["ld_normal"] for l in ph[h]] for a, ph in par_actif.items() if ph[h]}
        noms = list(diffs)
        tirages = []
        for _ in range(1000):
            ech = [x for a in (rnd.choice(noms) for _ in noms) for x in diffs[a]]
            tirages.append(sum(ech) / len(ech))
        tirages.sort()
        moy = sum(x for v in diffs.values() for x in v) / sum(len(v) for v in diffs.values())
        r["difference_log_densite"] = {"moyenne": round(moy, 5), "ic95": [round(tirages[25], 5), round(tirages[974], 5)]}
        s = r["student"]
        ok = (0.75 <= s["couverture_80"] <= 0.85 and 0.55 <= s["couverture_60"] <= 0.65 and tirages[25] > 0)
        r["critere_horizon"] = ok
        critere = critere and ok
        res["ensemble"][f"{h} j"] = r
    res["critere_remplacement_atteint"] = critere
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res["ensemble"], ensure_ascii=False, indent=1), "\ncritère :", critere)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
