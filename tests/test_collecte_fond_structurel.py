import collecte_fond_structurel as f


def test_pays_reels_ecarte_les_agregats():
    js = [{}, [{"id": "FRA", "region": {"value": "Europe & Central Asia"}},
               {"id": "WLD", "region": {"value": "Aggregates"}}, {"id": "EUU", "region": {"value": "Aggregates"}}]]
    assert f.pays_reels(js) == {"FRA"}


def test_lire_wgi_garde_les_pays_et_les_valeurs():
    js = [{}, [{"countryiso3code": "FRA", "date": "2024", "value": 71.234},
               {"countryiso3code": "WLD", "date": "2024", "value": 50.0},
               {"countryiso3code": "SOM", "date": "2024", "value": None}]]
    assert f.lire_wgi(js, {"FRA", "SOM"}) == {"FRA": (71.2, 2024)}


def test_lire_cpi_derniere_annee_sans_agregats():
    texte = "entity,code,year,cpi_score\nFrance,FRA,2024,67\nFrance,FRA,2025,69\nWorld,OWID_WRL,2025,43\nX,,2025,1\n"
    assert f.lire_cpi(texte) == {"FRA": (69.0, 2025)}


def test_assembler_gouvernance_seulement_si_six_scores():
    wgi = {k: {"FRA": (60.0, 2024)} for k in f.WGI}
    wgi["va"]["SOM"] = (10.0, 2024)
    p = f.assembler(wgi, {"FRA": (69.0, 2025)})
    assert p["FRA"]["gouvernance"] == 60.0 and p["FRA"]["cpi"] == {"score": 69.0, "annee": 2025}
    assert p["SOM"]["gouvernance"] is None and p["SOM"]["cpi"] is None
