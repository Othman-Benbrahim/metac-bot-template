"""Distribution numérique postée telle quelle : la fonction de répartition d'une règle codée, évaluée sur la grille
même de la question Metaculus, sans repasser par des quantiles interpolés (2026-12-18, relectures de la règle de
comptage : 6 quantiles déplaçaient la masse d'un demi-pas ; repasser la grille par `from_question` écrase la masse
posée près d'une borne fermée, car la bibliothèque décale toute valeur à moins d'un « tampon » de la borne).

La normalisation de Metaculus (masse minimale, plafond par case) est appliquée par la bibliothèque elle-même
(`_standardize_cdf`), puis la grille est validée comme `get_cdf` le fait. `CdfDirecte.get_cdf` rend cette grille ;
AlphabetBot._aggregate_predictions la laisse passer telle quelle quand elle est seule.
"""
from __future__ import annotations

from typing import Callable

from forecasting_tools import NumericDistribution, Percentile


def grille(lb: float, ub: float, zero_point: float | None, n: int) -> list[float]:
    """Les n abscisses de la grille de la question (formule de forecasting_tools, `_cdf_location_to_nominal_location`)."""
    out = []
    for i in range(n):
        l_ = i / (n - 1)
        if zero_point is None:
            out.append(lb + (ub - lb) * l_)
        else:
            r = (ub - zero_point) / (lb - zero_point)
            out.append(lb + (ub - lb) * (r ** l_ - 1) / (r - 1))
    return out


class CdfDirecte(NumericDistribution):
    cdf_directe: list[Percentile] | None = None

    def get_cdf(self) -> list[Percentile]:
        if not self.cdf_directe:
            return super().get_cdf()
        NumericDistribution.model_validate(NumericDistribution(
            declared_percentiles=list(self.cdf_directe), open_upper_bound=self.open_upper_bound,
            open_lower_bound=self.open_lower_bound, upper_bound=self.upper_bound, lower_bound=self.lower_bound,
            zero_point=self.zero_point, standardize_cdf=self.standardize_cdf))
        return list(self.cdf_directe)


def construire(question, F: Callable[[float], float], F_gauche: Callable[[float], float],
               affiches: list[tuple[float, float]]) -> CdfDirecte:
    """F = P(X ≤ x), F_gauche = P(X < x). `affiches` : quelques (probabilité, valeur) pour le texte et les champs
    déclarés. Lève une exception si la grille ne passe pas la validation (l'appelant garde alors la prévision du bot)."""
    n = question.cdf_size or 201
    base = NumericDistribution.from_question([Percentile(percentile=p, value=x) for p, x in affiches], question)
    xs = grille(question.lower_bound, question.upper_bound, question.zero_point, n)
    ps = [F(x) for x in xs]
    ps[0] = F_gauche(xs[0]) if question.open_lower_bound else 0.0
    if not question.open_upper_bound:
        ps[-1] = 1.0
    # pente infime (≤ 2e-3 au total) : les paliers de la règle deviendraient sinon des pas de 5e-5 tout juste, que
    # l'arrondi fait passer sous le minimum de Metaculus
    eps = 2e-3
    ps = [p * (1 - eps) + eps * i / (n - 1) for i, p in enumerate(ps)]
    if not question.open_upper_bound:
        ps[-1] = 1.0
    st = base._standardize_cdf(ps)
    d = CdfDirecte(**{k: getattr(base, k) for k in type(base).model_fields}, cdf_directe=[
        Percentile(value=x, percentile=p) for x, p in zip(xs, st)])
    d.get_cdf()                       # validation maintenant, dans le try de l'appelant
    return d
