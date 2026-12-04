"""/pol/ : comptage du vocabulaire sans rien garder du texte ; reprise après le dernier message compté ; adaptateur."""
from datetime import date, timedelta

import adaptateurs as ad
import adaptateurs_sources_c  # noqa: F401
import collecte_pol as cp

T0 = 1764806400          # 2025-12-04T00:00:00Z


def test_compter_vocabulaire_et_reprise():
    msgs = [{"no": 1, "time": T0, "sub": "The <b>Deep State</b>", "com": "x"},
            {"no": 2, "time": T0 + 60, "com": "nothing here, globalist singular"},
            {"no": 3, "time": T0 + 86400, "com": "the great&nbsp;reset? no: <br>Great Reset yes"},
            {"no": 4, "time": T0 + 86400, "com": "ILLUMINATI"}]
    par_jour, dernier = cp.compter(msgs, 0)
    assert par_jour == {"2025-12-04": [2, 1], "2025-12-05": [2, 2]} and dernier == 4
    par_jour, dernier = cp.compter(msgs, 3)              # reprise : seuls les messages > 3
    assert par_jour == {"2025-12-05": [1, 1]} and dernier == 4


def test_adaptateur_omet_jour_courant_et_journees_maigres(tmp_path):
    hier = (date.today() - timedelta(days=1)).isoformat()
    avant = (date.today() - timedelta(days=2)).isoformat()
    auj = date.today().isoformat()
    (tmp_path / "pol-comptes.csv").write_text(
        f"jour,messages,complot\n{avant},800,3\n{hier},100000,250\n{auj},50000,90\n", encoding="utf-8")
    assert ad.lire("pol_complot", tmp_path) == [(hier, 2.5)]
    assert ad.lire("pol_complot:messages", tmp_path) == [(hier, 100000.0)]
