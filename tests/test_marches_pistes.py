import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import marches_pistes as mp  # noqa: E402


def test_niveaux_ronds_entre_2_et_20_pour_cent():
    n = mp.niveaux_ronds(100000.0, 5000.0)
    assert (105000.0, 1) in n and (95000.0, -1) in n and (120000.0, 1) in n and (80000.0, -1) in n
    assert all(0.02 <= abs(k / 100000 - 1) <= 0.20 for k, _ in n)


def test_z_offre_connue_la_veille():
    jours = [f"2020-{1 + k // 28:02d}-{1 + k % 28:02d}" for k in range(300)]
    v = np.exp(np.linspace(0, 1, 300))
    v[250] *= 1.5          # saut le jour 250
    assert mp.z_offre(jours, v, jours[250]) is not None
    assert abs(mp.z_offre(jours, v, jours[250])) < 5       # le saut du jour même n'est pas lu
    assert mp.z_offre(jours, v, jours[251]) > 5            # il est lu le lendemain


def test_stable_sans_parametre_egale_la_reference():
    q = {"sg": 0.6, "h": 30, "nu": 5.0, "z": 2.0, "x": math.log(1.1), "forme": "touche"}
    assert abs(mp.p_stable(q, 0.0, 0.0) - mp.p_stable(q)) < 1e-15
    assert mp.p_stable(q, 0.3) > mp.p_stable(q)
    assert mp.p_stable(dict(q, forme="date"), 0.0, 0.3) > mp.p_stable(dict(q, forme="date"))


def test_naissance_w1_est_la_brique():
    q = {"s30": 0.8, "s1": 0.5, "h": 30, "forme": "date", "x": 0.1, "nu": None, "N": 252}
    assert mp.p_naissance(q, 1.0) > mp.p_naissance(q, 0.0)

