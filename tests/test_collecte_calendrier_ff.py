import collecte_calendrier_ff as cf


def test_nettoyer_retire_la_prevision():
    e = cf.nettoyer("forexfactory", {"title": "CPI m/m", "country": "USD", "date": "2026-12-10T07:30:00-05:00",
                                     "impact": "High", "forecast": "0.3%", "previous": "0.2%"})
    assert e == {"site": "forexfactory", "title": "CPI m/m", "country": "USD", "date": "2026-12-10T07:30:00-05:00",
                 "impact": "High", "previous": "0.2%"}
    assert "forecast" not in e
    assert cf.nettoyer("x", {"title": "sans date"}) is None


def test_fusion_ajoute_et_complete():
    a = [{"site": "ff", "title": "CPI", "country": "USD", "date": "d1", "impact": "High", "vu": "v0"}]
    n = [{"site": "ff", "title": "CPI", "country": "USD", "date": "d1", "impact": "High", "actual": "0.4%"},
         {"site": "ff", "title": "PPI", "country": "USD", "date": "d2", "impact": "Medium"}]
    tout, aj, co = cf.fusionner(a, n, "v1")
    assert (aj, co) == (1, 1)
    assert tout[0]["actual"] == "0.4%" and tout[0]["vu"] == "v0"
    assert tout[1]["vu"] == "v1"


def test_adresses_des_quatre_sites():
    urls = [u for _, _, u in cf.adresses()]
    assert len(urls) == 8 and all(u.startswith("https://nfs.faireconomy.media/") for u in urls)
