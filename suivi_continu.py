"""Suivi « valide à tout moment » d'un écart de score (2026-12-15, accord de l'auteur : « On fait le 1 et le 2 »).

Idée (veille du 15/12 : Anytime-Valid Off-Policy Evaluation for LLMs, arXiv 2612.20518 ; méthode de pari de
Waudby-Smith et Ramdas, « Estimating means of bounded random variables by betting », JRSS-B 2024) : un capital de pari
contre l'hypothèse « l'écart moyen vaut au moins m » ; tant que l'hypothèse est vraie, ce capital ne dépasse 1/alpha
qu'avec une probabilité au plus alpha, MÊME si on le regarde après chaque nouvelle donnée (inégalité de Ville). On peut
donc suivre un banc au fil des résolutions et s'arrêter dès que c'est net, sans fausser le verdict.

Outil pour les PROCHAINS préenregistrements ; ne s'applique à aucun banc déjà lancé (règle « un seul passage »).

    capital(ecarts, m)        -> capital après chaque donnée (écarts dans [-1, 1], ex. Brier B − Brier A)
    rejette(ecarts, m, alpha) -> premier rang où « écart moyen ≥ m » est rejeté (None sinon)
    borne_haute(ecarts, alpha)-> borne haute de l'écart moyen, valable à tout moment (suite de confiance)
"""
from __future__ import annotations

LAMBDA_MAX = 0.5


def capital(ecarts: list[float], m: float = 0.0) -> list[float]:
    """Capital du pari contre H0 : E[écart] ≥ m (on gagne quand l'écart est sous m). Mise prévisible (aGRAPA borné)."""
    k, out = 1.0, []
    s = s2 = 0.0
    for t, d in enumerate(ecarts):
        x = m - max(-1.0, min(1.0, d))                 # > 0 en moyenne si H0 est fausse (écart sous m)
        moy = s / t if t else 0.0
        var = (s2 / t - moy * moy) if t else 1.0
        lam = 0.0 if t == 0 else max(0.0, min(LAMBDA_MAX / (1 + abs(m)), moy / (var + moy * moy + 1e-12)))
        k *= 1 + lam * x                                # 1 + lam*x > 0 car |x| ≤ 1 + |m| et lam ≤ 0,5/(1+|m|)
        out.append(k)
        s += x
        s2 += x * x
    return out


def rejette(ecarts: list[float], m: float = 0.0, alpha: float = 0.05) -> int | None:
    """Premier rang (1, 2, …) où le capital atteint 1/alpha : « l'écart moyen est sous m », valable à tout moment."""
    for i, k in enumerate(capital(ecarts, m), 1):
        if k >= 1 / alpha:
            return i
    return None


def borne_haute(ecarts: list[float], alpha: float = 0.05, pas: float = 0.001) -> float:
    """Plus petite valeur m pour laquelle « écart moyen ≥ m » a été rejeté à un moment (borne haute, suite de confiance
    à 1 − alpha, intersection des passés) ; 1 si rien n'est rejeté."""
    m = -1.0
    while m <= 1.0:
        if max(capital(ecarts, m), default=1.0) >= 1 / alpha:
            return round(m, 6)
        m += pas
    return 1.0

