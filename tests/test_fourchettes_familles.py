"""Banc des fourchettes par famille (preenregistrements/fourchettes-familles.md)."""
import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import fourchettes_familles as ff  # noqa: E402


def test_centiles_normale_et_lognormale():
    q = ff.centiles(4.0, 0.5, 7 / 365, "normale")
    assert q[0.1] < 4.0 < q[0.9] and abs((q[0.9] - 4.0) - (4.0 - q[0.1])) < 1e-9
    q = ff.centiles(100.0, 0.2, 7 / 365, "lognormale")
    assert abs(math.log(q[0.9] / 100) + math.log(q[0.1] / 100)) < 1e-9


def test_etat_n_utilise_que_le_passe():
    pts = [(f"2020-01-{i:02d}", float(i)) for i in range(1, 32)] + [("2020-02-01", 1000.0)]
    s0, sig, j0 = ff.etat(pts, "2020-02-01", "normale")
    assert s0 == 31.0 and j0 == "2020-01-31"


def test_departs_communs_et_mesure():
    import random
    rng = random.Random(1)
    pts, v = [], 100.0
    d = date(2017, 1, 1)
    for i in range(900):
        v *= math.exp(rng.gauss(0, 0.01))
        pts.append((date.fromordinal(d.toordinal() + i).isoformat(), v))
    S = {"A": pts, "B": pts[10:]}
    dep = ff.departs_communs(S)
    assert dep and dep[0] >= date(2018, 1, 1)
    m = ff.mesurer(S, "lognormale", dep)
    assert m["violations_controle_1"] == 0 and m["series"]["A"]["7 j"]["n"] == m["series"]["B"]["7 j"]["n"]


def test_famille_sans_donnees_non_conclue_sans_annuler_les_autres(tmp_path, monkeypatch):
    import random
    rng = random.Random(2)
    pts, v = [], 3.0
    for i in range(1200):
        v += rng.gauss(0, 0.03)
        pts.append((date.fromordinal(date(2016, 6, 1).toordinal() + i).isoformat(), v))
    monkeypatch.setattr(ff, "fred", lambda s: pts)
    monkeypatch.setattr(ff, "sanite", lambda: {"passe": True})
    monkeypatch.setattr(ff, "SORTIE", tmp_path / "o.json")
    monkeypatch.setattr(ff.time, "sleep", lambda s: None)
    import collecte_actions as ca
    monkeypatch.setattr(ca, "cours", lambda s, d="": ())
    r = ff.principal()
    assert r["verdict"]["metaux"] == "non conclue (série manquante)"
    assert r["verdict"]["taux"] in ("critère atteint", "critère non atteint")


def test_avenant_metaux_jours_ouvres():
    import fourchettes_familles as ff
    pts = [("2026-12-11", 1.0), ("2026-12-12", 1.0), ("2026-12-13", 1.0), ("2026-12-14", 2.0)]
    assert ff.jours_ouvres(pts) == [("2026-12-11", 1.0), ("2026-12-14", 2.0)]
    assert ff.METAUX_AVENANT["series"]["XAG"] == "alphavantage"


def test_avenant_metaux_passe_simulee(tmp_path, monkeypatch):
    import types

    import fourchettes_familles as ff
    from datetime import timedelta
    j0 = date(2017, 1, 2)
    pts = [((j0 + timedelta(days=i)).isoformat(), 100 * math.exp(0.001 * i)) for i in range(3000)]
    monkeypatch.setattr(ff, "sanite", lambda: {"passe": True})
    monkeypatch.setattr(ff, "alphavantage", lambda s, m=None: pts)
    monkeypatch.setattr(ff, "SORTIE_METAUX", tmp_path / "m.json")
    monkeypatch.setattr(ff.time, "sleep", lambda s: None)
    monkeypatch.setitem(sys.modules, "collecte_actions", types.SimpleNamespace(cours=lambda s, d: tuple(pts)))
    r = ff.metaux()
    assert r["verdict"] in ("critère atteint", "critère non atteint") and r["controle_2"] and r["controle_1"]
    assert r["diagnostic_series"]["XAG"]["week_ends_retires"] > 0
    monkeypatch.setattr(ff, "alphavantage", lambda s, m=None: (m.append("quota") if m is not None else None) or [])
    r = ff.metaux()
    assert r["verdict"].startswith("non conclue") and r["motifs"]["XAG"] == ["quota"]
