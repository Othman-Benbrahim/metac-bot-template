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
