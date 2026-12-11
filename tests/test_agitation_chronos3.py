import json
import math

import numpy as np

import agitation_chronos3 as ac
import seuils_prix as sp


def _table(tmp_path, monkeypatch, actif, derniere, sig):
    f = tmp_path / "agitation-chronos3.json"
    f.write_text(json.dumps({"actifs": {actif: {"derniere_cloture": derniere, "sigma_horizon": sig}}}), encoding="utf-8")
    monkeypatch.setattr(sp, "AGITATION_CHRONOS3", f)
    sp._table_chronos3.cache_clear()


def test_vol_chronos3_pas_et_garde_fous(tmp_path, monkeypatch):
    sig = [0.01 * (k + 1) for k in range(90)]
    _table(tmp_path, monkeypatch, "CBBTCUSD", "2026-12-10", sig)
    t = sp.annees("2026-12-11", "2026-12-17")
    assert math.isclose(sp.vol_chronos3("CBBTCUSD", "2026-12-10", "2026-12-17", t), sig[6] / math.sqrt(t))
    assert sp.vol_chronos3("CBBTCUSD", "2026-12-09", "2026-12-17", t) is None          # table d'une autre clôture
    assert sp.vol_chronos3("DCOILBRENTEU", "2026-12-10", "2026-12-17", t) is None      # actif non testé
    assert sp.vol_chronos3("CBBTCUSD", "2026-12-10", "2027-06-17", sp.annees("2026-12-11", "2027-06-17")) is None
    _table(tmp_path, monkeypatch, "NASDAQCOM", "2026-12-11", sig)                      # vendredi
    t = sp.annees("2026-12-12", "2026-12-18")
    assert math.isclose(sp.vol_chronos3("NASDAQCOM", "2026-12-11", "2026-12-18", t), sig[4] / math.sqrt(t))   # 5 jours ouvrés
    monkeypatch.setattr(sp, "AGITATION_CHRONOS3_DANS_LE_BOT", False)
    assert sp.vol_chronos3("NASDAQCOM", "2026-12-11", "2026-12-18", t) is None
    sp._table_chronos3.cache_clear()


def test_sigmas_lus_sur_les_quantiles():
    niveaux = np.array([0.1, 0.16, 0.5, 0.84, 0.9])
    q = np.array([[90.0], [95.0], [100.0], [105.0], [110.0]])
    assert math.isclose(ac.sigmas(q, niveaux)[0], round((math.log(105) - math.log(95)) / 2, 6))


def test_estimer_emploie_la_table(tmp_path, monkeypatch):
    pts = sp.points("CBBTCUSD")
    derniere = pts[-1][0]
    from datetime import date, timedelta
    jour = (date.fromisoformat(derniere) + timedelta(days=1)).isoformat()
    fin = (date.fromisoformat(derniere) + timedelta(days=30)).isoformat()
    fiche = {"actif": "CBBTCUSD", "k": pts[-1][1] * 1.1, "type": "date", "au_dessus": True, "juge": "cloture",
             "lu_par": "modele", "echeance": fin}
    _table(tmp_path, monkeypatch, "OTHER", derniere, [0.05] * 90)
    sans = sp.estimer("", jour, fin, fiche)
    _table(tmp_path, monkeypatch, "CBBTCUSD", derniere, [0.2] * 90)
    avec = sp.estimer("", jour, fin, fiche)
    sp._table_chronos3.cache_clear()
    assert "agitation Chronos-3" in avec["loi"] and "agitation Chronos-3" not in sans["loi"]
    assert avec["p"] != sans["p"]


def test_garde_fous_supplementaires(tmp_path, monkeypatch):
    f = tmp_path / "agitation-chronos3.json"
    monkeypatch.setattr(sp, "AGITATION_CHRONOS3", f)
    for contenu in ("[]", '{"actifs": []}', '{"actifs": {"CBBTCUSD": "x"}}',
                    '{"actifs": {"CBBTCUSD": {"derniere_cloture": "2026-12-10", "sigma_horizon": [null, "a"]}}}',
                    '{"actifs": {"CBBTCUSD": {"derniere_cloture": "2026-12-10", "sigma_horizon": [NaN, 0.0]}}}', "pas du json"):
        f.write_text(contenu, encoding="utf-8")
        sp._table_chronos3.cache_clear()
        assert sp.vol_chronos3("CBBTCUSD", "2026-12-10", "2026-12-11", 1 / 365) is None
    _table(tmp_path, monkeypatch, "CBBTCUSD", "2026-12-10", [0.1] * 90)
    assert sp.vol_chronos3("CBBTCUSD", "2026-12-10", "2026-12-10", 1 / 365) is None            # pas < 1
    assert sp.vol_chronos3("CBBTCUSD", "2026-12-10", "2026-12-17T12:00:00", 6 / 365) is not None   # heure ignorée
    sp._table_chronos3.cache_clear()


def test_ferie_nasdaq_compte_comme_dans_l_essai(tmp_path, monkeypatch):
    sig = [0.01 * (k + 1) for k in range(90)]
    _table(tmp_path, monkeypatch, "NASDAQCOM", "2026-12-23", sig)              # Noël férié le 2026-12-25
    sp.feries_nasdaq.cache_clear()
    t = sp.annees("2026-12-24", "2026-12-30")
    assert math.isclose(sp.vol_chronos3("NASDAQCOM", "2026-12-23", "2026-12-30", t), sig[3] / math.sqrt(t))   # 24, 28, 29, 30
    sp._table_chronos3.cache_clear()


def test_touche_jugee_sur_la_seance_jamais_chronos(tmp_path, monkeypatch):
    pts = sp.points("NASDAQCOM")
    derniere = pts[-1][0]
    from datetime import date, timedelta
    jour = (date.fromisoformat(derniere) + timedelta(days=1)).isoformat()
    fin = (date.fromisoformat(derniere) + timedelta(days=30)).isoformat()
    _table(tmp_path, monkeypatch, "NASDAQCOM", derniere, [0.2] * 90)
    seance = sp.estimer("", jour, fin, {"actif": "NASDAQCOM", "k": pts[-1][1] * 1.1, "type": "touche", "au_dessus": True,
                                        "juge": "seance", "lu_par": "modele", "echeance": fin})
    cloture = sp.estimer("", jour, fin, {"actif": "NASDAQCOM", "k": pts[-1][1] * 1.1, "type": "touche", "au_dessus": True,
                                         "juge": "cloture", "lu_par": "modele", "echeance": fin})
    sp._table_chronos3.cache_clear()
    assert "agitation Chronos-3" not in seance["loi"] and "agitation Chronos-3" in cloture["loi"]
