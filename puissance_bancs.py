"""Combien de questions faut-il pour voir un écart de Brier ? (2026-12-15, accord de l'auteur : « On fait le 1 et le 2 »)

Simulation, pas de données réelles : des questions oui/non dont la vraie probabilité q suit une loi Beta(0,8 ; 0,8)
(beaucoup de questions proches de 0 ou de 1, comme sur les plateformes) ; deux prévisionnistes bruitent q sur l'échelle
logit (écart-type tauA et tauB) ; l'issue est tirée selon q. On mesure l'écart moyen de Brier (B − A), son écart-type
par question, et la probabilité que les critères du banc des dossiers (verdict 1 : écart ≤ −0,01 ET borne haute de
l'intervalle à 95 % sous 0) soient atteints avec n questions résolues ; et, pour comparaison, le suivi continu
(suivi_continu.rejette, marge 0) sur les mêmes données. Sert à fixer les seuils des PROCHAINS préenregistrements ; ne
change aucun banc lancé.
    python puissance_bancs.py        # écrit registre/puissance-bancs.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

import suivi_continu as sc

SORTIE = Path("registre/puissance-bancs.json")
GRAINE, TIRAGES = 20261215, 2000


def tirer(n: int, tau_a: float, tau_b: float, rng: np.random.Generator) -> np.ndarray:
    q = rng.beta(0.8, 0.8, n)
    lq = np.log(np.clip(q, 1e-4, 1 - 1e-4) / (1 - np.clip(q, 1e-4, 1 - 1e-4)))
    a = 1 / (1 + np.exp(-(lq + rng.normal(0, tau_a, n))))
    b = 1 / (1 + np.exp(-(lq + rng.normal(0, tau_b, n)))) if tau_b > 0 else q
    y = (rng.random(n) < q).astype(float)
    return (b - y) ** 2 - (a - y) ** 2


def puissance(n: int, tau_a: float, tau_b: float, rng, tirages: int = TIRAGES) -> dict:
    ok = cont = 0
    for _ in range(tirages):
        d = tirer(n, tau_a, tau_b, rng)
        m, se = d.mean(), d.std(ddof=1) / math.sqrt(n)
        ok += (m <= -0.01) and (m + 1.96 * se < 0)
        cont += sc.rejette(list(d), 0.0, 0.05) is not None
    return {"critere_banc": round(ok / tirages, 3), "suivi_continu": round(cont / tirages, 3)}


def main() -> int:
    rng = np.random.default_rng(GRAINE)
    cas = []
    for tau_a, tau_b in ((1.0, 0.8), (1.0, 0.6), (1.0, 0.4), (0.8, 0.6)):
        grand = tirer(400_000, tau_a, tau_b, rng)
        delta, sigma = float(grand.mean()), float(grand.std())
        n80 = math.ceil(((1.96 + 0.84) * sigma / abs(delta)) ** 2) if delta < 0 else None
        cas.append({"tau_a": tau_a, "tau_b": tau_b, "ecart_moyen": round(delta, 4), "ecart_type": round(sigma, 4),
                    "n_pour_80pc_intervalle_seul": n80,
                    "puissance": {str(n): puissance(n, tau_a, tau_b, rng, 500 if n > 200 else TIRAGES)
                                  for n in (50, 100, 200, 400)}})
        print(json.dumps(cas[-1], ensure_ascii=False))
    # verdict 2 du banc des dossiers : taux de base C contre 0,25 constant (= toujours 0,5), 50 questions
    v2 = []
    for tau_c in (1.0, 0.6):
        ok = 0
        for _ in range(TIRAGES):
            q = rng.beta(0.8, 0.8, 50)
            lq = np.log(np.clip(q, 1e-4, 1 - 1e-4) / (1 - np.clip(q, 1e-4, 1 - 1e-4)))
            c = 1 / (1 + np.exp(-(lq + rng.normal(0, tau_c, 50))))
            y = (rng.random(50) < q).astype(float)
            ok += ((c - y) ** 2).mean() - 0.25 <= -0.02
        v2.append({"tau_c": tau_c, "probabilite_verdict_2_a_50": round(ok / TIRAGES, 3)})
    out = {"objet": "puissance des bancs (simulation, aucun banc lancé n'est modifié)", "graine": GRAINE,
           "verdict_1": cas, "verdict_2": v2}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(v2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
