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
    html = ("<tr><td>2026 - 11</td><td>30.1 GB</td><td>98,765,432</td></tr>"
            "<tr><td>2026 - 10</td><td>29.9 GB</td><td>97,000,001</td></tr>")
    assert cr.parties_lichess(html) == {("parties_classees", "2026-11"): 98765432.0,
                                        ("parties_classees", "2026-10"): 97000001.0}
