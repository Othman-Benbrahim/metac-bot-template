import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import marches_seance as ms  # noqa: E402


def _serie(n=200, graine=3):
    rng = np.random.default_rng(graine)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    h = c * np.exp(np.abs(rng.normal(0, 0.01, n)))
    b = c * np.exp(-np.abs(rng.normal(0, 0.01, n)))
    return {"jours": [f"2020-{1 + k // 28:02d}-{1 + k % 28:02d}" for k in range(n)], "haut": h, "bas": b, "cloture": c}


def test_parkinson_positive_et_du_bon_ordre():
    d = _serie()
    s_cl, s_pk = ms.vols(d, 150)
    assert s_cl > 0 and s_pk > 0 and 0.05 < s_pk / s_cl < 5


def test_issue_jugee_au_plus_haut():
    d = _serie()
    qs = ms.questions("LTC-USD", d, "0000", "9999", "9999")
    assert qs and all(q["forme"] == "touche" for q in qs)
    q = next(x for x in qs if x["h"] == 7)
    assert 0 <= q["c1"] <= 1 and 0 <= q["d1"] <= 1


def test_nu_seulement_bitcoin_ether_et_120_jours():
    assert ms.nu_de("BTC-USD", 30) == 5.0 and ms.nu_de("LTC-USD", 30) is None and ms.nu_de("ETH-USD", 200) is None


def test_touche_plus_probable_avec_plus_de_volatilite():
    assert ms.p_touche(math.log(1.1), 0.8, 30, None) > ms.p_touche(math.log(1.1), 0.4, 30, None)
