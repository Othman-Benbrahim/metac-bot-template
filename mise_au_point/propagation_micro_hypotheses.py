"""Essai « propagation pour cibler les micro-hypothèses » (preenregistrements/propagation-micro-hypotheses.md, validé par
l'auteur le 2026-12-12 à 6 h 32 ; précisions techniques écrites avant tout calcul). UNE seule passe.
    uv run python mise_au_point/propagation_micro_hypotheses.py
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

SORTIE = Path("registre/propagation-micro-hypotheses.json")
RETARDS, N_MIN, Q, GRAINE, TIRAGES = 12, 24, 0.05, 20261212, 2000


def series_uniques():
    s = ec.assembler(ec.charger(ec.DOSSIER, automatique=False))
    S = mh.Series({n["id"]: n for n in s["noeuds"]}, ad.REG)
    par_serie = {}
    for nid in sorted(S.s):
        par_serie.setdefault(S.s[nid][0], nid)          # un compartiment représentant par série
    return S, par_serie


def r_epoque(dates: list[str], x, y, k: int, debut: str, fin: str) -> tuple[float, int]:
    n = len(x)
    if k >= n:
        return 0.0, 0
    d = np.array([s[:4] for s in dates])                  # année (année ISO pour les semaines), comme le moteur
    dedans = (d >= debut) & (d <= fin)
    ok = dedans[: n - k] & dedans[k:]
    xa, yb = x[: n - k][ok], y[k:][ok]
    if len(xa) < N_MIN or xa.std() == 0 or yb.std() == 0:
        return 0.0, len(xa)
    return float(np.corrcoef(xa, yb)[0, 1]), len(xa)


def aligner(S, a: str, b: str):
    """Comme Series.paire, mais avec les dates complètes des périodes (pour couper au jour près)."""
    sa, sb = S.s[a][1], S.s[b][1]
    pas = "semaine" if max(cb.pas_jours(sa), cb.pas_jours(sb)) <= 10 else "mois"
    ga, gb = S.groupe(a, pas), S.groupe(b, pas)
    cles = sorted(set(ga) & set(gb))
    if len(cles) < 3:
        return None
    x, y = np.array([ga[k] for k in cles]), np.array([gb[k] for k in cles])
    return [str(k) for k in cles[1:]], np.diff(x), np.diff(y)


def meilleure(al, debut: str, fin: str):
    """Meilleure corrélation, retards 0..12, deux sens ; p bilatéral × 26 ; None si < 24 points à tout retard."""
    dates, x, y = al
    best, nmax = None, 0
    for k in range(RETARDS + 1):
        for xx, yy in ((x, y), (y, x)):
            r, n = r_epoque(dates, xx, yy, k, debut, fin)
            nmax = max(nmax, n)
            if n >= N_MIN and (best is None or abs(r) > abs(best[0])):
                best = (r, n)
    if best is None:
        return None
    r, n = best
    z = math.atanh(max(-0.999999, min(0.999999, r))) * math.sqrt(n - 3)
    p = min(1.0, 2 * (1 - mh.N.cdf(abs(z))) * 2 * (RETARDS + 1))
    return {"r": abs(r), "n": n, "p": p}


def epoque(S, paires, debut, fin) -> dict:
    res = {}
    for (a, b), al in paires.items():
        m = meilleure(al, debut, fin)
        if m:
            res[(a, b)] = m
    cles = list(res)
    for c, ok in zip(cles, mh.bh([res[c]["p"] for c in cles], Q)):
        res[c]["relie"] = bool(ok)
    return res


def rangs(v: np.ndarray) -> np.ndarray:
    ordre = np.argsort(v, kind="mergesort")
    r = np.empty(len(v))
    r[ordre] = np.arange(1, len(v) + 1)
    for val in np.unique(v):                            # ex æquo au rang moyen
        m = v == val
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def auc(score: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    pos, neg = (y == 1) & (w > 0), (y == 0) & (w > 0)
    if not pos.any() or not neg.any():
        return float("nan")
    sp, wp, sn, wn = score[pos], w[pos], score[neg], w[neg]
    tot = 0.0
    for s, ww in zip(sp, wp):
        tot += ww * (np.sum(wn[sn < s]) + 0.5 * np.sum(wn[sn == s]))
    return tot / (wp.sum() * wn.sum())


def mesure(S, par_serie, paires, A, B) -> dict:
    EA, EB = epoque(S, paires, *A), epoque(S, paires, *B)
    voisins = {}
    for (a, b), m in EA.items():
        if m["relie"]:
            voisins.setdefault(a, {})[b] = m["r"]
            voisins.setdefault(b, {})[a] = m["r"]
    juges = [c for c in EA if c in EB and not EA[c]["relie"]]
    if not juges:
        return {"paires_jugees": 0, "verdict_partiel": "aucune paire jugée"}
    temoin = np.array([EA[c]["r"] for c in juges])
    act = np.array([sum(voisins.get(a, {})[z] * voisins.get(b, {})[z]
                        for z in set(voisins.get(a, {})) & set(voisins.get(b, {}))) for a, b in juges])
    y = np.array([int(EB[c]["relie"]) for c in juges])
    combo = (rangs(temoin) + rangs(act)) / 2
    series = sorted({s for c in juges for s in c})
    idx = {s: i for i, s in enumerate(series)}
    ia, ib = np.array([idx[a] for a, _ in juges]), np.array([idx[b] for _, b in juges])
    w1 = np.ones(len(juges))
    a_t, a_c, a_a = auc(temoin, y, w1), auc(combo, y, w1), auc(act, y, w1)
    rng = np.random.default_rng(GRAINE)
    deltas = []
    for _ in range(TIRAGES):
        mult = np.bincount(rng.integers(0, len(series), len(series)), minlength=len(series))
        w = (mult[ia] * mult[ib]).astype(float)
        d = auc(combo, y, w) - auc(temoin, y, w)
        if not math.isnan(d):
            deltas.append(d)
    ic = [float(np.percentile(deltas, 2.5)), float(np.percentile(deltas, 97.5))] if deltas else [float("nan")] * 2
    return {"series": len(series), "paires_presentes_A": len(EA), "liens_A": int(sum(m["relie"] for m in EA.values())),
            "paires_jugees": len(juges), "liens_nouveaux_B": int(y.sum()),
            "paires_activees": int((act > 0).sum()), "auc_temoin": a_t, "auc_temoin_plus_activation": a_c,
            "auc_activation_seule": a_a, "delta": a_c - a_t, "ic95": ic, "tirages_valides": len(deltas),
            "gagne": bool(not math.isnan(a_c - a_t) and a_c - a_t > 0 and ic[0] > 0)}


def principal() -> dict:
    S, par_serie = series_uniques()
    ids = [par_serie[s] for s in sorted(par_serie)]
    paires = {}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            sa, sb = S.s[a][0], S.s[b][0]
            if sa == sb or not cb.compatibles(sa, sb) or mh.meme_nature(sa, sb):
                continue
            al = aligner(S, a, b)
            if al:
                paires[(a, b)] = al
    R = {"preenregistrement": "preenregistrements/propagation-micro-hypotheses.md", "paires_candidates": len(paires)}
    R["essai"] = mesure(S, par_serie, paires, ("0000", "2015-12-31￿"), ("2016-01-01", "2022-12-31￿"))
    if R["essai"].get("gagne"):
        R["controle_final"] = mesure(S, par_serie, paires, ("0000", "2022-12-31￿"), ("2023-01-01", "9999"))
        ok = R["controle_final"].get("gagne")
    else:
        ok = False
    R["verdict"] = ("la propagation gagne les deux fois : les micro-hypothèses testeront d'abord les paires activées"
                    if ok else ("la propagation gagne l'essai mais pas le contrôle final : observation, rien ne change"
                                if R["essai"].get("gagne") else "la propagation ne gagne pas : observation, rien ne change"))
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
