"""2026-12-05 : puits rivières (réponses d'agences simulées ; aucun accès réseau)."""
import asyncio
from datetime import date

import pytest

import alphabet_puits as ap
import puits_rivieres as pr


def test_choisir_station_du_cours_d_eau_la_plus_proche():
    st = [{"id": "a", "nom": "MISSISSIPPI RIVER AT ST. LOUIS, MO", "riviere": "", "lat": 38.629, "lon": -90.179},
          {"id": "b", "nom": "MISSOURI RIVER AT ST. CHARLES, MO", "riviere": "", "lat": 38.789, "lon": -90.482},
          {"id": "c", "nom": "MISSISSIPPI RIVER AT GRAFTON, IL", "riviere": "", "lat": 38.968, "lon": -90.429}]
    assert pr.choisir(st, "Mississippi River", "St. Louis", 38.627, -90.199)["id"] == "a"
    with pytest.raises(pr.StationIntrouvable):
        pr.choisir(st, "Ohio River", "Cairo", 37.0, -89.2)


def test_noms_allemands():
    assert pr.nom_allemand("the Rhine") == "rhein" and pr.nom_allemand("Rhin") == "rhein"


def test_pegelonline_moyenne_du_jour(monkeypatch):
    async def faux(url, params=None, **k):
        if url.endswith("stations.json"):
            assert params["waters"] == "RHEIN"
            return [{"uuid": "u1", "longname": "KAUB", "water": {"longname": "RHEIN"}, "latitude": 50.085,
                     "longitude": 7.765, "timeseries": [{"shortname": "W"}]}]
        return [{"timestamp": "2026-12-01T00:00:00+01:00", "value": 80}, {"timestamp": "2026-12-01T12:00:00+01:00", "value": 90},
                {"timestamp": "2026-12-02T00:00:00+01:00", "value": 70}]
    monkeypatch.setattr(ap, "_get", faux)
    r = asyncio.run(pr.rivieres("DE", "Rhine", "Kaub", 50.08, 7.76, "hauteur", "2026-11-20", avant=date(2026, 12, 5)))
    assert [p["valeur"] for p in r["points"]] == [85.0, 70.0] and r["station"] == "u1"
    assert "KAUB" in r["titre"]


def test_hubeau_unites(monkeypatch):
    async def faux(url, params=None, **k):
        if url.endswith("/referentiel/stations"):
            return {"data": [{"code_station": "F700000103", "libelle_station": "La Seine à Paris - Austerlitz",
                              "libelle_cours_eau": "La Seine", "latitude_station": 48.844, "longitude_station": 2.366}]}
        return {"data": [{"date_obs_elab": "2026-11-30", "resultat_obs_elab": 350000.0}]}
    monkeypatch.setattr(ap, "_get", faux)
    r = asyncio.run(pr.rivieres("FR", "la Seine", "Paris", 48.85, 2.35, "débit", avant=date(2026, 12, 5)))
    assert r["points"][0]["valeur"] == 350.0 and "m³/s" in r["unite"]


def test_borne_a_la_date_d_information(monkeypatch):
    async def faux(url, params=None, **k):
        if "monitoring-locations" in url:
            return {"features": [{"id": "USGS-07010000", "properties": {"monitoring_location_name": "MISSISSIPPI RIVER AT ST. LOUIS, MO"},
                                  "geometry": {"coordinates": [-90.179, 38.629]}}]}
        return {"features": [{"properties": {"time": "2026-11-01", "value": "100000", "unit_of_measure": "ft^3/s"}},
                             {"properties": {"time": "2026-12-04", "value": "90000"}}], "links": []}
    monkeypatch.setattr(ap, "_get", faux)
    r = asyncio.run(pr.rivieres("US", "Mississippi", "St. Louis", 38.63, -90.2, avant=date(2026, 11, 15)))
    assert [p["date"] for p in r["points"]] == ["2026-11-01"]


def test_pays_non_couvert():
    with pytest.raises(ap.ErreurSource):
        asyncio.run(pr.rivieres("BR", "Amazon"))
