import random

import suivi_continu as sc


def test_faux_rejets_sous_h0_limites_meme_en_regardant_tout_le_temps():
    rng = random.Random(3)
    faux = sum(sc.rejette([rng.uniform(-0.3, 0.3) for _ in range(300)], 0.0, 0.05) is not None for _ in range(400))
    assert faux / 400 <= 0.07


def test_rejette_un_vrai_ecart_et_borne_haute():
    rng = random.Random(4)
    d = [rng.uniform(-0.3, 0.3) - 0.08 for _ in range(400)]
    assert sc.rejette(d, 0.0) is not None
    b = sc.borne_haute(d, 0.05, pas=0.005)
    assert -0.08 <= b <= 0.0


def test_capital_reste_positif_avec_ecarts_extremes():
    assert all(k > 0 for k in sc.capital([1, -1, 1, -1, 1, 1, 1], 0.0))
