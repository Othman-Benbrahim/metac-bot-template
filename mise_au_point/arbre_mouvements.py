"""Essai « l'arbre anticipe les mouvements » (preenregistrements/arbre-mouvements.md, validé par l'auteur le 2026-12-12 à
6 h 42 ; précisions techniques écrites avant tout calcul). UNE seule passe.
    uv run python mise_au_point/arbre_mouvements.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import adaptateurs as ad  # noqa: E402
import calibrer as cb  # noqa: E402
import ecosystemes as ec  # noqa: E402
import micro_hypotheses as mh  # noqa: E402
from mise_au_point.propagation_micro_hypotheses import auc, rangs  # noqa: E402

SORTIE = Path("registre/arbre-mouvements.json")
FENETRE, MIN_FENETRE, SEUIL, GRAINE, TIRAGES = 36, 24, 2.0, 20261212, 2000


def mois_suivant(m: str) -> str:
    a, n = int(m[:4]), int(m[5:7])
    return f"{a + (n == 12)}-{n % 12 + 1:02d}"


def z_mensuels(serie) -> dict[str, float]:
    g = cb.regrouper(serie, "mois")
    mois = sorted(g)
    var = {}
    for a, b in zip(mois, mois[1:]):
        if mois_suivant(a) == b:
            var[b] = g[b] - g[a]
    out = {}
    cles = sorted(var)
    for m in cles:
        avant, k = [], m
        for _ in range(FENETRE):
            a, n = int(k[:4]), int(k[5:7])
            k = f"{a - (n == 1)}-{(n - 2) % 12 + 1:02d}"
            if k in var:
                avant.append(var[k])
        if len(avant) >= MIN_FENETRE:
            s = float(np.std(avant))
            if s > 0:
                out[m] = (var[m] - float(np.mean(avant))) / s
    return out


def principal() -> dict:
    s = ec.assembler(ec.charger(ec.DOSSIER, automatique=False))
    S = mh.Series({n["id"]: n for n in s["noeuds"]}, ad.REG)
    serie_de = {nid: S.s[nid][0] for nid in S.s}
    rep = {}
    for nid in sorted(S.s):
        rep.setdefault(serie_de[nid], nid)
    voisins = {sr: set() for sr in rep}
    liens = [(r["de"], r["vers"]) for r in s["relations"] if not r.get("module") and r["de"] != r["vers"]]
    liens += [(p["de"], p["vers"]) for p in s["ponts"] if p["resolu"] and p["de"] != p["vers"]]
    for a, b in liens:
        if a in serie_de and b in serie_de and serie_de[a] != serie_de[b]:
            voisins[serie_de[a]].add(serie_de[b])
            voisins[serie_de[b]].add(serie_de[a])
    Z = {sr: z_mensuels(S.s[nid][1]) for sr, nid in rep.items()}
    R = {"preenregistrement": "preenregistrements/arbre-mouvements.md", "series": len(rep),
         "series_avec_voisin": sum(1 for v in voisins.values() if v)}

    def mesure(debut: str, fin: str | None) -> dict:
        L = []
        for sr, z in Z.items():
            if not voisins[sr]:
                continue
            for t, zt in z.items():
                t1 = mois_suivant(t)
                if t < debut or (fin and t > fin) or t1 not in z:
                    continue
                act = sum(abs(Z[v][t]) for v in voisins[sr] if t in Z[v])
                L.append((sr, abs(zt), act, int(abs(z[t1]) > SEUIL)))
        if not L:
            return {"lignes": 0, "gagne": False}
        temoin = np.array([x[1] for x in L])
        act = np.array([x[2] for x in L])
        y = np.array([x[3] for x in L])
        combo = (rangs(temoin) + rangs(act)) / 2
        series = sorted({x[0] for x in L})
        idx = np.array([series.index(x[0]) for x in L])
        w1 = np.ones(len(L))
        a_t, a_c, a_a = auc(temoin, y, w1), auc(combo, y, w1), auc(act, y, w1)
        rng = np.random.default_rng(GRAINE)
        deltas = []
        for _ in range(TIRAGES):
            mult = np.bincount(rng.integers(0, len(series), len(series)), minlength=len(series)).astype(float)
            w = mult[idx]
            d = auc(combo, y, w) - auc(temoin, y, w)
            if not math.isnan(d):
                deltas.append(d)
        ic = [float(np.percentile(deltas, 2.5)), float(np.percentile(deltas, 97.5))]
        return {"lignes": len(L), "series": len(series), "mouvements_forts": int(y.sum()),
                "taux_mouvements_forts": float(y.mean()), "auc_temoin": a_t, "auc_temoin_plus_activation": a_c,
                "auc_activation_seule": a_a, "delta": a_c - a_t, "ic95": ic,
                "gagne": bool(a_c - a_t > 0 and ic[0] > 0)}

    R["essai"] = mesure("2016-01", "2022-11")
    if R["essai"]["gagne"]:
        R["controle_final"] = mesure("2023-01", None)
    ok = R["essai"]["gagne"] and R.get("controle_final", {}).get("gagne", False)
    R["verdict"] = ("gagne les deux fois : l'arbre peut signaler chaque mois les compartiments à surveiller" if ok else
                    ("gagne l'essai mais pas le contrôle final : observation" if R["essai"]["gagne"]
                     else "ne gagne pas : observation"))
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
