"""Calibrage de la brique « série à une date » (preenregistrements/series-a-une-date.md). Un seul passage.

    python mise_au_point/series_date_essai.py   # écrit registre/mise-au-point/series-a-une-date.json
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import series_date as sd

SORTIE = Path("registre") / "mise-au-point" / "series-a-une-date.json"
HORIZONS = (7, 30, 90)
CRITERE = ("grand_lac_sale_sud_ft", "grand_lac_sale_nord_ft", "suisse_regions_tres_sec_plus", "MORTGAGE30US")
COMPTES = {"suisse_regions_tres_sec_plus", "suisse_regions_sec_plus"}
SAISONS = {12: "hiver", 1: "hiver", 2: "hiver", 3: "printemps", 4: "printemps", 5: "printemps", 6: "été", 7: "été",
           8: "été", 9: "automne", 10: "automne", 11: "automne"}


def charger() -> dict[str, list[tuple[date, float]]]:
    s = defaultdict(list)
    for f, cs, cj, cv in ((Path("registre/series-publiques.csv"), "serie", "jour", "valeur"),
                          (Path("registre/fred.csv"), "serie", "jour", "valeur")):
        if not f.exists():
            continue
        for r in csv.DictReader(f.open(encoding="utf-8")):
            if r[cs] in sd.SERIES:
                try:
                    s[r[cs]].append((date.fromisoformat(r[cj]), float(r[cv])))
                except ValueError:
                    continue
    return {k: sorted(v) for k, v in s.items()}


def dedans(y: float, bas: float, haut: float, compte: bool) -> float:
    if compte and (y == bas or y == haut) and bas != haut:
        return 0.5
    if compte and bas == haut == y:
        return 0.5
    return 1.0 if bas <= y <= haut else 0.0


def calibrer(pts: list[tuple[date, float]], serie: str, h: int) -> dict:
    _, tol, _ = sd.SERIES[serie]
    debut = pts[0][0] + timedelta(days=3653)
    ancres, dernier = [], None
    for d, _ in pts:
        if d < debut or d + timedelta(days=h) > pts[-1][0]:
            continue
        if dernier is None or (d - dernier).days >= 7:
            ancres.append(d)
            dernier = d
    c80 = c60 = 0.0
    n = 0
    larg, par_saison = [], defaultdict(lambda: [0.0, 0])
    for d0 in ancres:
        c = sd.centiles(pts, d0, h, serie)
        y = sd.valeur_au(pts, d0 + timedelta(days=h), tol)
        if not c or y is None:
            continue
        q = dict(c)
        a80 = dedans(y, q[0.1], q[0.9], serie in COMPTES)
        c80 += a80
        c60 += dedans(y, q[0.2], q[0.8], serie in COMPTES)
        n += 1
        larg.append(q[0.9] - q[0.1])
        par_saison[SAISONS[d0.month]][0] += a80
        par_saison[SAISONS[d0.month]][1] += 1
    if not n:
        return {"n": 0}
    r80, r60 = c80 / n, c60 / n
    return {"n": n, "couverture_80": round(r80, 3), "couverture_60": round(r60, 3),
            "atteint": 0.75 <= r80 <= 0.85 and 0.55 <= r60 <= 0.65,
            "largeur_mediane_10_90": round(statistics.median(larg), 3),
            "couverture_80_par_saison": {k: round(v[0] / v[1], 3) for k, v in par_saison.items() if v[1]}}


def principal() -> int:
    s = charger()
    r = {"preenregistrement": "series-a-une-date.md", "series": {}}
    for serie in sd.SERIES:
        if serie not in s:
            r["series"][serie] = {"note": "absente au moment du calcul"}
            continue
        r["series"][serie] = {"periode": [s[serie][0][0].isoformat(), s[serie][-1][0].isoformat()],
                              "critere": serie in CRITERE,
                              **{f"h{h}": calibrer(s[serie], serie, h) for h in HORIZONS}}
        print(serie, json.dumps({h: r["series"][serie][f"h{h}"] for h in HORIZONS}, ensure_ascii=False), flush=True)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
