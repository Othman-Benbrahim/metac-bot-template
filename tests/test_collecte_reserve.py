import collecte_reserve as cr


def test_cftc_net_et_part():
    rows = [{"cftc_contract_market_code": "067651", "report_date_as_yyyy_mm_dd": "2026-12-01T00:00:00.000",
             "noncomm_positions_long_all": "287747", "noncomm_positions_short_all": "246157", "open_interest_all": "1850112"},
            {"cftc_contract_market_code": "999999", "report_date_as_yyyy_mm_dd": "2026-12-01T00:00:00.000",
             "noncomm_positions_long_all": "1", "noncomm_positions_short_all": "1", "open_interest_all": "1"}]
    d = cr.lignes_cftc(rows)
    assert d[("petrole_wti:net_non_commerciaux", "2026-12-01")] == 41590
    assert abs(d[("petrole_wti:part_nette", "2026-12-01")] - 41590 / 1850112) < 1e-12 and len(d) == 3


def test_energinet_moyenne_quotidienne():
    rec = [{"HourDK": "2025-09-30T23:00:00", "PriceArea": "DK1", "SpotPriceEUR": 92.0},
           {"HourDK": "2025-09-30T22:00:00", "PriceArea": "DK1", "SpotPriceEUR": 100.0},
           {"TimeDK": "2025-10-01T00:00:00", "PriceArea": "DK2", "DayAheadPriceEUR": 50.0}]
    d = cr.jours_energinet(rec)
    assert d == {("prix_jour_dk1", "2025-09-30"): 96.0, ("prix_jour_dk2", "2025-10-01"): 50.0}


def test_lichess_tableau():
    html = ("lichess_db_standard_rated_2026-11.pgn.zst 98765432\n"
            "lichess_db_standard_rated_2026-10.pgn.zst 97,000,001\n\nautre ligne 12\n")
    assert cr.parties_lichess(html) == {("parties_classees", "2026-11"): 98765432.0,
                                        ("parties_classees", "2026-10"): 97000001.0}


def test_bts_colonnes_tsi():
    rows = [{"obs_date": "2025-01-01T00:00:00.000", "tsi_total": "140.5", "tsi_freight": "135", "autre": "3"},
            {"obs_date": "2025-02-01T00:00:00.000", "tsi_total": "", "tsi_freight": "136"}]
    assert cr.lignes_bts(rows) == {("tsi_total", "2025-01"): 140.5, ("tsi_freight", "2025-01"): 135.0,
                                   ("tsi_freight", "2025-02"): 136.0}


def test_jsonstat_irlande():
    js = {"id": ["STATISTIC", "TLIST(M1)", "C01779V03424"], "size": [2, 2, 2],
          "dimension": {"STATISTIC": {"category": {"index": ["CPM01C06", "CPM01C07"]}},
                        "TLIST(M1)": {"category": {"index": ["2025M01", "2025M02"]}},
                        "C01779V03424": {"category": {"index": ["01", "-"], "label": {"01": "Food", "-": "All items"}}}},
          "value": [9, 0.1, 9, 0.2, 9, 4.1, 9, 4.2]}
    assert cr.lignes_jsonstat(js, {"CPM01C07": "a12", "CPM01C06": "a1"}) == {
        ("a1", "2025-01"): 0.1, ("a1", "2025-02"): 0.2, ("a12", "2025-01"): 4.1, ("a12", "2025-02"): 4.2}


def test_jsonstat_cso_mois_sans_m_et_toutes_statistiques():
    # format réel de la CSO (sonde du 2026-12-12) : mois « 197511 », catégorie d'ensemble « - » en tête
    js = {"id": ["STATISTIC", "TLIST(M1)", "C01779V03424"], "size": [2, 2, 2],
          "dimension": {"STATISTIC": {"category": {"index": ["CPM01C08", "CPM01C01"]}},
                        "TLIST(M1)": {"category": {"index": ["197511", "197512"]}},
                        "C01779V03424": {"category": {"index": ["-", "01"], "label": {"-": "All items", "01": "Food"}}}},
          "value": [1.0, 9, 2.0, 9, 3.0, 9, 4.0, 9]}
    assert cr.lignes_jsonstat(js, prefixe="ie_") == {("ie_CPM01C08", "1975-11"): 1.0, ("ie_CPM01C08", "1975-12"): 2.0,
                                                     ("ie_CPM01C01", "1975-11"): 3.0, ("ie_CPM01C01", "1975-12"): 4.0}


def test_jsonstat_ssb_et_requete_pxweb():
    js = {"id": ["Konsumgrp", "ContentsCode", "Tid"], "size": [1, 1, 2],
          "dimension": {"Konsumgrp": {"category": {"index": {"TOTAL": 0}, "label": {"TOTAL": "CPI Total index"}}},
                        "ContentsCode": {"category": {"index": {"KpiIndMnd": 0}}},
                        "Tid": {"category": {"index": {"1920M03": 0, "1920M04": 1}}}},
          "value": [100.0, 101.5]}
    assert cr.lignes_jsonstat(js, prefixe="no_") == {("no_KpiIndMnd", "1920-03"): 100.0, ("no_KpiIndMnd", "1920-04"): 101.5}
    meta = {"variables": [{"code": "Konsumgrp", "values": ["01", "TOTAL"], "valueTexts": ["Food", "CPI Total index"]},
                          {"code": "ContentsCode", "values": ["KpiIndMnd"]},
                          {"code": "Tid", "values": ["1920M03"], "time": True}]}
    q = cr.requete_pxweb(meta)["query"]
    assert q[0]["selection"] == {"filter": "item", "values": ["TOTAL"]}
    assert q[1]["selection"]["filter"] == "all" and q[2]["selection"]["filter"] == "all"


def test_snotel_mediane_par_etat(monkeypatch):
    monkeypatch.setattr(cr, "SNOTEL_ETATS", ("CO",))
    monkeypatch.setattr(cr.time, "sleep", lambda s: None)

    class R:
        def __init__(self, j):
            self._j = j

        def json(self):
            return self._j

    def faux(c, url, params=None):
        if url.endswith("/stations"):
            return R([{"stationTriplet": f"{i}:CO:SNTL"} for i in range(6)])
        return R([{"stationTriplet": f"{i}:CO:SNTL", "data": [{"values": [{"date": "2025-01-01", "value": float(i)}]}]}
                  for i in range(6)] + [{"stationTriplet": "x", "data": [{"values": [{"date": "2025-01-02", "value": 1.0}]}]}])
    monkeypatch.setattr(cr, "obtenir", faux)
    d = cr.snotel(None, {})
    assert d == {("neige_co", "2025-01-01"): 2.5}      # 2025-01-02 : une seule station (< 5) → écarté


def test_conteneurs_sg_long_et_large():
    import collecte_reserve as cr
    long = [["month", "container_throughput"], ["2019-01", "3,100.5"], ["2019-02", "2900"], ["bad", "x"]]
    assert cr.lignes_conteneurs_sg(long) == {("teu_SG", "2019-01-01"): 3100.5, ("teu_SG", "2019-02-01"): 2900.0}
    large = [["DataSeries", "2025Dec", "2025Nov"], ["Total Container Throughput", "3500", "3400"], ["Other", "1", "2"]]
    assert cr.lignes_conteneurs_sg(large) == {("teu_SG", "2025-12-01"): 3500.0, ("teu_SG", "2025-11-01"): 3400.0}
    assert cr.lignes_conteneurs_sg([]) == {}


def test_crea():
    import collecte_reserve as cr
    L = [{"commodity_group": "coal", "pricing_scenario": "default", "date": "2022-02-24", "value_eur": "40.5"},
         {"commodity_group": "crude_oil", "pricing_scenario": "default", "date": "2022-02-24", "value_eur": "100"},
         {"commodity_group": "coal", "pricing_scenario": "pricecap", "date": "2022-02-24", "value_eur": "999"},
         {"commodity_group": "coal", "pricing_scenario": "default", "date": "bad", "value_eur": "1"}]
    assert cr.lignes_crea(L) == {("eur_coal", "2022-02-24"): 40.5, ("eur_crude_oil", "2022-02-24"): 100.0,
                                 ("eur_total", "2022-02-24"): 140.5}
