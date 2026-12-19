"""Missiles et drones par jour (2026-12-19)."""
import collecte_missiles as cm


def test_familles_et_totaux():
    table = cm.familles_modeles([{"model": "Shahed-136/131", "category": "UAV"},
                                 {"model": "X-101/X-555", "category": "cruise missile"}])
    assert cm.famille("Shahed-136/131", table) == "drones"
    assert cm.famille("Geran-4 and Geran-5", table) == "drones"            # absent de la table : mot-clé
    assert cm.famille("X-101/X-555 and Kalibr", table) == "missiles"       # premier modèle de la liste
    t = cm.totaux([
        {"time_start": "2026-12-18 18:00", "time_end": "2026-12-19 07:30", "model": "Shahed-136/131",
         "launched": "155.0", "destroyed": "126.0"},
        {"time_start": "2026-12-18 18:00", "time_end": "2026-12-19 07:30", "model": "X-101/X-555",
         "launched": "10", "destroyed": ""}], table)
    assert t[("2026-12-19", "drones")] == (155.0, 126.0)
    assert t[("2026-12-19", "missiles")] == (10.0, 0.0)
    assert t[("2026-12-19", "total")] == (165.0, 126.0)
    assert ("2026-12-19", "bilan_national") not in t                      # aucune ligne « Ukraine » ici


def test_fusion_sans_regard_vers_l_avant():
    n = {("2026-12-18", "total"): (100.0, 90.0)}
    premiere = cm.fusionner([], n, "2026-12-19", premiere=True)
    assert premiere[0]["vu_le"] == "2026-12-19"                            # historique : lendemain
    n2 = {("2026-12-18", "total"): (100.0, 90.0), ("2026-12-19", "total"): (50.0, 40.0)}
    suite = cm.fusionner(premiere, n2, "2026-12-19", premiere=False)
    assert [r["vu_le"] for r in suite] == ["2026-12-19", "2026-12-19"]
    revise = cm.fusionner(suite, {("2026-12-18", "total"): (101.0, 90.0)}, "2026-12-21", premiere=False)
    assert revise[0]["vu_le"] == "2026-12-21" and revise[0]["lances"] == "101"   # révision datée de sa découverte


def test_outil_missiles():
    import alphabet_puits as ap_
    L = [{"jour": "2026-12-18", "famille": "total", "lances": "100", "abattus": "90", "vu_le": "2026-12-18"},
         {"jour": "2026-12-18", "famille": "drones", "lances": "95", "abattus": "88", "vu_le": "2026-12-20"}]
    assert [p["valeur"] for p in ap_.lire_missiles(L, "total", "abattus")] == [90.0]
    d = ap_.lire_missiles(L, "drones", "lances")
    assert d[0]["publie_le"] == "2026-12-20"
    from datetime import date
    assert ap_._releve("s", "t", "u", d, date(2026, 12, 19))["points"] == []
    assert "missiles_ukraine" in ap_.CATALOGUE


def test_mixte_et_reconnaissance():
    table = cm.familles_modeles([{"model": "Shahed-136/131", "category": "UAV"},
                                 {"model": "Kalibr", "category": "cruise missile"},
                                 {"model": "Orlan-10", "category": "UAV", "type": "reconnaissance"}])
    assert table["Orlan-10"] == "reconnaissance"
    assert cm.famille("Reconnaissance UAV", table) == "reconnaissance"
    assert cm.famille("Kalibr and Shahed-136/131", table) == "mixte"
    t = cm.totaux([{"time_end": "2026-12-19 07:30", "model": "Kalibr and Shahed-136/131", "launched": "30",
                    "destroyed": "20"}], table)
    assert t == {("2026-12-19", "total"): (30.0, 20.0)}                     # mêlée : total seulement


def test_bilan_national_et_incertains():
    table = cm.familles_modeles([{"model": "Shahed-136/131", "category": "UAV"}])
    t = cm.totaux([
        {"time_end": "2026-12-19 07:30", "model": "Shahed-136/131", "target": "Ukraine", "launched": "155", "destroyed": "126"},
        {"time_end": "2026-12-19 07:30", "model": "Geran-4 and Geran-5", "target": "west", "launched": "23", "destroyed": "23"},
        {"time_end": "2026-12-19 07:30", "model": "Картограф", "target": "east", "launched": "1", "destroyed": "1"}], table)
    assert t[("2026-12-19", "bilan_national")] == (155.0, 126.0)
    assert t[("2026-12-19", "drones")] == (178.0, 149.0)
    assert t[("2026-12-19", "total")] == (179.0, 150.0)                   # le modèle en cyrillique : total seulement
