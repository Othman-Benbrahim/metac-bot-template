"""Alertes aériennes en Ukraine : union des intervalles par oblast, découpe par jour, adaptateur."""
from pathlib import Path

import adaptateurs as ad
import collecte_alertes_ukraine as ca


def test_union_et_decoupe_par_jour(tmp_path):
    lignes = [
        {"oblast": "Kharkivska oblast", "started_at": "2025-01-01 22:00:00+00:00", "finished_at": "2025-01-02 02:00:00+00:00"},
        {"oblast": "Kharkivska oblast", "started_at": "2025-01-01 23:00:00+00:00", "finished_at": "2025-01-02 01:00:00+00:00"},
        {"oblast": "Kyiv City", "started_at": "2025-01-03 10:00:00+00:00", "finished_at": "2025-01-03 10:30:00+00:00"},
        {"oblast": "", "started_at": "x", "finished_at": "y"},
    ]
    H = ca.heures_par_jour(ca.intervalles(lignes))
    assert H[("Kharkivska oblast", "2025-01-01")] == 2.0       # 22 h → minuit, chevauchement compté une fois
    assert H[("Kharkivska oblast", "2025-01-02")] == 2.0
    assert H[("Kharkivska oblast", "2025-01-03")] == 0.0       # jour sans alerte : 0
    assert H[("Kyiv City", "2025-01-01")] == 0.0 and H[("Kyiv City", "2025-01-03")] == 0.5
    f = tmp_path / "alertes-ukraine.csv.gz"
    ca.ecrire(H, f)
    s = ad.ADAPTATEURS["alertes_ukraine"](tmp_path)
    assert s == [("2025-01-01", 1.0), ("2025-01-02", 1.0)]      # dernier jour omis ; moyenne des deux oblasts
    assert ad.ADAPTATEURS["alertes_ukraine"](tmp_path, "Kharkivska") == [("2025-01-01", 2.0), ("2025-01-02", 2.0)]
