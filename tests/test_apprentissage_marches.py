import json
import math
import random
from datetime import date, timedelta

import apprentissage_marches as am
import seuils_prix as spx


def _serie(seed):
    random.seed(seed)
    d, v, out = date(2019, 1, 1), 100.0, []
    while d < date(2025, 3, 1):
        v *= math.exp(random.gauss(0, 0.015))
        out.append((d.isoformat(), v))
        d += timedelta(days=1)
    return out


def test_passage_retro_puis_en_avant(tmp_path, monkeypatch):
    S = {a: _serie(i) for i, a in enumerate(am.ACTIFS)}
    monkeypatch.setattr(spx, "points", lambda a: S[a])
    monkeypatch.setattr(am, "REG", tmp_path)
    monkeypatch.setattr(am, "DOSSIER", tmp_path / "apprentissage")
    monkeypatch.setattr(am, "DEBUT_RETRO", "2024-10-01")
    r1 = am.passer("2025-03-01")
    assert r1["retro"] > 0 and r1["nouvelles_en_avant"] == len(am.ACTIFS) and r1["reglages"] >= 5
    avant = (tmp_path / "apprentissage" / "previsions.jsonl").read_text()
    r2 = am.passer("2025-03-01")                                # même jour : rien de nouveau, rien de réécrit
    assert r2["nouvelles_en_avant"] == 0 and r2["retro"] == r1["retro"]
    assert (tmp_path / "apprentissage" / "previsions.jsonl").read_text() == avant
    L = json.loads(avant.splitlines()[0])
    assert len(L["questions"]) == 48 and all(0.01 <= p <= 0.99 for q in L["questions"] for p in q["p"].values())
    S2 = json.loads((tmp_path / "apprentissage" / "scores.json").read_text())
    assert S2["phases"]["retro"]["SP500"]["questions_notees"]["en_service"] > 0
    R = json.loads((tmp_path / "apprentissage" / "reglages.json").read_text())
    assert all(v["coupure"] == k for k, v in R.items())         # chaque réglage ne voit que son passé


def test_issue_et_proba():
    assert am.issue_y("date", 1, 105, {"s_fin": 106, "max": 110, "min": 90}) == 1
    assert am.issue_y("touche", -1, 95, {"s_fin": 106, "max": 110, "min": 96}) == 0
    p0 = am.proba("date", 100, 105, True, 0.3, 30, None, 252)
    assert p0 < am.proba("date", 100, 105, True, 0.3, 30, None, 252, m=0.01)
