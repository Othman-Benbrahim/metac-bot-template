import collecte_marches_bots as cb


def test_cumuler():
    t0 = 1609459200000                          # 2021-01-01 00:00 UTC
    D = cb.cumuler([(t0, 0.0001), (t0 + 8 * 3600e3, 0.0002), (t0, 0.0001), (t0 + 24 * 3600e3, -0.0003)])
    assert D == {"2021-01-01": 0.0003, "2021-01-02": -0.0003} or abs(D["2021-01-01"] - 0.0003) < 1e-12
    assert cb.jour_ms(t0) == "2021-01-01"
