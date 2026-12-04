"""Brouillage GPS (gpsjam.org) : niveaux, agrégation par zone, reprise des jours, adaptateur (2026-12-04)."""
from datetime import date

import adaptateurs as ad
import collecte_brouillage_gps as cb


def test_niveaux_et_agregation():
    assert cb.niveau(100, 1) == "vert" and cb.niveau(90, 5) == "jaune" and cb.niveau(50, 20) == "rouge"
    assert cb.niveau(0, 0) == "vide"
    lignes = [("h1", 100, 1), ("h2", 50, 20), ("h3", 90, 5), ("h4", 0, 0)]
    zones = {"h1": ["FI", "zone_baltique"], "h2": ["RU", "zone_baltique"], "h3": ["FI"], "h4": ["FI"]}
    r = cb.agreger(lignes, lambda h: zones[h])
    assert r["zone_baltique"] == [2, 0, 1] and r["FI"] == [2, 1, 0] and r["RU"] == [1, 0, 1]


def test_jours_a_relever():
    j = cb.a_relever({"2026-12-03"}, date(2026, 12, 4), n=3)
    assert j == [date(2026, 12, 2), date(2026, 12, 1), date(2026, 11, 30)]
    assert cb.a_relever(set(), date(2022, 2, 15), n=10) == [date(2022, 2, 14)]


def test_adaptateur(tmp_path):
    (tmp_path / "brouillage-gps.csv").write_text(
        "jour,zone,zones_observees,zones_jaunes,zones_rouges\n"
        "2026-12-01,zone_golfe_ormuz,40,4,10\n2026-12-01,FI,3,0,1\n2026-12-02,zone_golfe_ormuz,20,0,0\n")
    assert ad.lire("brouillage_gps:zone_golfe_ormuz", tmp_path) == [("2026-12-01", 25.0), ("2026-12-02", 0.0)]
    assert ad.lire("brouillage_gps:zone_golfe_ormuz:perturbees", tmp_path)[0] == ("2026-12-01", 35.0)
    assert ad.lire("brouillage_gps:FI", tmp_path) == []                     # trop peu d'hexagones observés
    assert ad.lire("brouillage_gps:FI:observees", tmp_path) == [("2026-12-01", 3.0)]
