"""Sources exotiques (2026-11-30), formats vus par la sonde (run 46419489274) : bornage, pas de description gardée."""
import asyncio
from datetime import date

import pytest

import alphabet_puits as ap


def faux(rep):
    async def f(url, params=None, headers=None, json_=True):
        return rep(url, params) if callable(rep) else rep
    return f


def test_rancongiciels_sans_description(monkeypatch):
    monkeypatch.setattr(ap, "_get", faux([
        {"activity": "Professional Services", "country": "US", "description": "SSNs, bank statements",
         "discovered": "2026-11-29T13:19:04.030289+00:00", "group_name": "rhysida", "post_title": "Garcia Law, LLC"},
        {"activity": "Retail", "country": "US", "discovered": "2026-11-30T05:22:13+00:00", "group_name": "x", "post_title": "Y"}]))
    r = asyncio.run(ap.rancongiciels(pays="us", avant=date(2026, 11, 29)))
    assert [p["date"] for p in r["points"]] == ["2026-11-29"] and "rhysida" in r["points"][0]["titre"]
    assert "SSN" not in str(r)


def test_epss(monkeypatch):
    monkeypatch.setattr(ap, "_get", faux({"data": [{"cve": "CVE-2024-3400", "epss": "0.930340000", "percentile": "0.99892",
                                                    "date": "2026-11-29", "time-series": [
                                                        {"epss": "0.91", "percentile": "0.998", "date": "2026-11-28"}]}]}))
    r = asyncio.run(ap.epss("cve-2024-3400"))
    assert [(p["date"], p["valeur"]) for p in r["points"]] == [("2026-11-28", 0.91), ("2026-11-29", 0.93034)]


def test_meteo_spatiale_kp_et_alertes_sans_previsions(monkeypatch):
    kp = [{"time_tag": "2026-11-23T00:00:00", "Kp": 0.67}, {"time_tag": "2026-11-23T15:00:00", "Kp": 1.67},
          {"time_tag": "2026-11-24T00:00:00", "Kp": 5.0}]
    al = [{"issue_datetime": "2026-11-30 09:51:54.837", "message": "Space Weather Message Code: ALTEF3\r\nSerial Number: 3780"
           "\r\n\r\nCONTINUED ALERT: Electron 2MeV Integral Flux exceeded 1,000pfu"},
          {"issue_datetime": "2026-11-29 10:00:00", "message": "Space Weather Message Code: WATA50\r\nWATCH: Geomagnetic Storm"}]
    monkeypatch.setattr(ap, "_get", faux(lambda u, p: al if "alerts" in u else kp))
    r = asyncio.run(ap.meteo_spatiale("kp"))
    assert [(p["date"], p["valeur"]) for p in r["points"]] == [("2026-11-23", 1.67), ("2026-11-24", 5.0)]
    a = asyncio.run(ap.meteo_spatiale("alertes"))
    assert len(a["points"]) == 1 and a["points"][0]["titre"].startswith("ALTEF3 : CONTINUED ALERT")


def test_fec_retard_de_publication(monkeypatch):
    def rep(u, p):
        if "search" in u:
            return {"results": [{"candidate_id": "P80000001", "name": "DOE, JANE", "office_full": "President",
                                 "has_raised_funds": True}]}
        return {"results": [{"cycle": 2028, "receipts": 1000.0, "disbursements": 10, "last_cash_on_hand_end_period": 990,
                             "coverage_end_date": "2026-09-30T00:00:00"}]}
    monkeypatch.setattr(ap, "_get", faux(rep))
    assert asyncio.run(ap.fec("Doe", avant=date(2026, 10, 25)))["points"] == []          # 31 jours de délai de dépôt
    assert asyncio.run(ap.fec("Doe", avant=date(2026, 10, 31)))["points"][0]["valeur"] == 1000.0


def test_alertes_israel_par_jour_hors_exercices(monkeypatch):
    monkeypatch.setattr(ap, "_get", faux([
        {"id": 7676, "alerts": [{"time": 1795412074, "cities": ["a", "b"], "threat": 0, "isDrill": False}]},
        {"id": 7674, "alerts": [{"time": 1794389135, "cities": ["c"], "threat": 3, "isDrill": False},
                                {"time": 1794389137, "cities": ["d"], "threat": 3, "isDrill": True}]}]))
    r = asyncio.run(ap.alertes_israel())
    assert [p["valeur"] for p in r["points"]] == [1.0, 1.0]


def test_alertes_ukraine_refuse_le_passe(monkeypatch):
    monkeypatch.setattr(ap, "_get", faux({"states": [{"name_en": "Kyiv oblast", "alert": True,
                                                      "changed": "2026-11-30T10:00:00Z"}]}))
    assert asyncio.run(ap.alertes_ukraine())["points"][0]["valeur"] == 1.0
    with pytest.raises(ap.ErreurSource):
        asyncio.run(ap.alertes_ukraine(avant=date(2026, 1, 1)))


def test_reponses_inattendues(monkeypatch):
    monkeypatch.setattr(ap, "_get", faux({"error": {"code": "OVER_RATE_LIMIT"}}))
    with pytest.raises(ap.ErreurSource):
        asyncio.run(ap.fec("Doe"))
    with pytest.raises(ap.ErreurSource):
        asyncio.run(ap.rancongiciels())
    monkeypatch.setattr(ap, "_get", faux([{"alerts": [{"time": 1795412074, "cities": ["a"], "isDrill": False},
                                                      {"time": 1795412080, "cities": ["b"], "threat": 0, "isDrill": False}]}]))
    assert asyncio.run(ap.alertes_israel())["points"][0]["valeur"] == 2.0       # menace absente sur une alerte
    monkeypatch.setattr(ap, "_get", faux([{"group_name": "x", "attackdate": "2026-11-01T00:00:00Z"}]))
    assert asyncio.run(ap.rancongiciels())["points"] == []                      # jamais la date d'attaque
    assert "rancongiciels" in ap.CATALOGUE_EXOTIQUES
