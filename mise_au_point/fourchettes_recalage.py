"""Fourchettes de prix : recalage en continu sur les erreurs passées (preenregistrements/fourchettes-recalage-continu.md).

Pour chaque ancrage, les percentiles recalés viennent des erreurs normalisées z de la famille dont l'échéance est
strictement antérieure à l'ancrage (aucun regard vers l'avant). Comparé au log-normal en service sur les mêmes ancrages
(depuis 2020). Un seul passage par famille.

    python mise_au_point/fourchettes_recalage.py [--actions]
Sortie : registre/mise-au-point/fourchettes-recalage[-actions].json
"""
from __future__ import annotations

import bisect
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import seuils_prix as sp

ACTIONS = "--actions" in sys.argv
SORTIE = Path("registre") / "mise-au-point" / ("fourchettes-recalage-actions.json" if ACTIONS else "fourchettes-recalage.json")
ACTIFS = list(sp.ACTIONS) if ACTIONS else ["CBBTCUSD", "CBETHUSD", "DCOILBRENTEU", "NASDAQCOM", "SP500", "DJIA"]
PS = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)
DEBUT_EVAL = "2020-01-01"
MIN_RESERVOIR = 100
GRAINE = 20261201


def quantile(s: list[float], p: float) -> float:
    k = p * (len(s) - 1)
    i = int(k)
    return s[i] if i + 1 >= len(s) else s[i] + (k - i) * (s[i + 1] - s[i])


def pinball(y: float, q: dict[float, float]) -> float:
    return sum(max(p * (y - v), (p - 1) * (y - v)) for p, v in q.items()) / len(q)


def ancrages() -> list[dict]:
    """Une ligne par (actif, ancrage, horizon) : y = log-rendement réalisé, e = σ √t, date d'échéance réelle."""
    out = []
    for a in ACTIFS:
        pts = sp.points(a)
        if len(pts) < 60:
            continue
        jours = [j for j, _ in pts]
        idx = dict(pts)
        d = date.fromisoformat(max(jours[31], "2018-01-01"))
        fin_serie = date.fromisoformat(jours[-1])
        while d + timedelta(days=15) <= fin_serie:
            e = sp.etat(a, d.isoformat(), 30)
            if e:
                s0, sig = e
                for h in (7, 14):
                    cible = (d + timedelta(days=h)).isoformat()
                    j_reel = next((x for x in jours if x >= cible), None)
                    if j_reel is None or idx[j_reel] <= 0:
                        continue
                    out.append({"actif": a, "ancrage": d.isoformat(), "h": h, "echeance": j_reel,
                                "y": math.log(idx[j_reel] / s0), "e": sig * math.sqrt(max(h / 365, 1 / 365))})
            d += timedelta(days=7)
    return out


def bilan(lignes: list[dict], bras: str) -> dict:
    n = len(lignes)
    pit = [l[f"rang_{bras}"] for l in lignes]
    return {"n": n, "couverture_80": round(sum(0.1 <= u <= 0.9 for u in pit) / n, 4),
            "couverture_60": round(sum(0.2 <= u <= 0.8 for u in pit) / n, 4),
            "sous_0_1": round(sum(u < 0.1 for u in pit) / n, 4), "au_dessus_0_9": round(sum(u > 0.9 for u in pit) / n, 4),
            "pinball_moyen": round(sum(l[f"pinball_{bras}"] for l in lignes) / n, 6)}


def principal() -> int:
    lignes = ancrages()
    res: dict = {"preenregistrement": "preenregistrements/fourchettes-recalage-continu.md", "ensemble": {}, "actifs": {}}
    rnd = random.Random(GRAINE)
    critere = True
    for h in (7, 14):
        lh = sorted((l for l in lignes if l["h"] == h), key=lambda l: l["ancrage"])
        par_echeance = sorted(lh, key=lambda l: l["echeance"])
        echeances = [l["echeance"] for l in par_echeance]
        evalues = []
        for l in lh:
            if l["ancrage"] < DEBUT_EVAL:
                continue
            k = bisect.bisect_left(echeances, l["ancrage"])          # échéances strictement antérieures
            reservoir = sorted(x["y"] / x["e"] for x in par_echeance[:k])
            if len(reservoir) < MIN_RESERVOIR:
                continue
            z = l["y"] / l["e"]
            q_n = {p: l["e"] * sp.quantile_normal(p) for p in PS}
            q_r = {p: l["e"] * quantile(reservoir, p) for p in PS}
            from statistics import NormalDist
            l["rang_normal"] = NormalDist().cdf(z)
            l["rang_recale"] = bisect.bisect_right(reservoir, z) / len(reservoir)
            l["pinball_normal"] = pinball(l["y"], q_n)
            l["pinball_recale"] = pinball(l["y"], q_r)
            evalues.append(l)
        r = {b: bilan(evalues, b) for b in ("normal", "recale")}
        diffs: dict[str, list[float]] = {}
        for l in evalues:
            diffs.setdefault(l["actif"], []).append(l["pinball_recale"] - l["pinball_normal"])
        noms = list(diffs)
        tirages = []
        for _ in range(1000):
            ech = [x for a in (rnd.choice(noms) for _ in noms) for x in diffs[a]]
            tirages.append(sum(ech) / len(ech))
        tirages.sort()
        tous = [x for v in diffs.values() for x in v]
        r["difference_pinball"] = {"moyenne": round(sum(tous) / len(tous), 6), "ic95": [round(tirages[25], 6), round(tirages[974], 6)]}
        s = r["recale"]
        ok = 0.75 <= s["couverture_80"] <= 0.85 and 0.55 <= s["couverture_60"] <= 0.65 and tirages[974] < 0
        r["critere_horizon"] = ok
        critere = critere and ok
        res["ensemble"][f"{h} j"] = r
        for a in noms:
            la = [l for l in evalues if l["actif"] == a]
            res["actifs"].setdefault(a, {})[f"{h} j"] = {b: bilan(la, b) for b in ("normal", "recale")}
    res["critere_remplacement_atteint"] = critere
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res["ensemble"], ensure_ascii=False, indent=1), "\ncritère :", critere)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
