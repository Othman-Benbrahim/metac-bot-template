

def test_lire_cas_animaux():
    """2026-12-19 : cas de grippe aviaire en Angleterre (API de recherche de gov.uk) ; zones écartées."""
    import alphabet_puits as ap_
    d = {"results": [
        {"title": "Bird flu: avian influenza prevention zone (AIPZ) (England)", "public_timestamp": "2026-11-12T16:25:23Z",
         "description": "All of England is in an avian influenza prevention zone (AIPZ)."},
        {"title": "Bird flu: fifth premises near Driffield, East Riding of Yorkshire, East Riding of Yorkshire (AIV2026/44)",
         "public_timestamp": "2026-12-11T18:55:27Z",
         "description": "Highly pathogenic avian influenza (HPAI) H5N1 was confirmed in commercial poultry on a fifth "
                        "premises near Driffield, East Riding of Yorkshire, East Riding of Yorkshire on 11 December 2026."},
        {"title": "Bird flu: second near Billinghay, North Kesteven, Lincolnshire (AIV 2026/48)",
         "public_timestamp": "2026-12-18T18:00:00Z",
         "description": "HPAI H5N1 was confirmed in commercial poultry on 18 December 2026."},
        {"title": "Bluetongue: extended restricted zone (BTD 2024/92, BTD 2024/112 and 2024/138)",
         "public_timestamp": "2026-11-01T08:00:00Z", "description": "Zone."},
        {"title": "Bird flu: premises near Little Waltham, Chelmsford, Essex (AIV2026/42)",
         "public_timestamp": "2026-12-10T08:00:00Z",
         "description": "HPAI H5N1 was confirmed in other captive birds on 9 December 2026."}]}
    pts = ap_.lire_cas_animaux(d)
    assert [p["date"] for p in pts] == ["2026-12-09", "2026-12-11", "2026-12-18"]
    assert pts[2]["titre"].startswith("AIV2026/48")
    assert "AIV2026/44" in pts[1]["titre"] and "volailles commerciales" in pts[1]["titre"] and "H5N1" in pts[1]["titre"]
    assert "autres oiseaux captifs" in pts[0]["titre"]
    assert "maladies_animales_angleterre" in ap_.CATALOGUE


def test_cas_animaux_sans_regard_vers_l_avant():
    """Un cas confirmé le 11 mais publié le 12 n'est pas lisible le 11 ; une référence publiée deux fois compte une fois."""
    from datetime import date

    import alphabet_puits as ap_
    d = {"results": [
        {"title": "Bird flu: near X (AIV2026/44)", "public_timestamp": "2026-12-12T09:00:00Z",
         "description": "HPAI H5N1 was confirmed in commercial poultry on 11 December 2026."},
        {"title": "Bird flu: near X, updated (AIV 2026/44)", "public_timestamp": "2026-12-14T09:00:00Z",
         "description": "HPAI H5N1 was confirmed in commercial poultry on 11 December 2026."}]}
    pts = ap_.lire_cas_animaux(d)
    assert len(pts) == 1 and pts[0]["publie_le"] == "2026-12-12"
    assert ap_._releve("s", "t", "u", pts, date(2026, 12, 11))["points"] == []
    assert len(ap_._releve("s", "t", "u", pts, date(2026, 12, 12))["points"]) == 1


def test_alertes_ukhsa():
    import alphabet_puits as ap_
    d = [{"status": "Green", "geography_name": "London", "geography_code": "E12000007", "refresh_date": "2026-12-13T09:00:00Z"},
         {"status": "Amber", "geography_name": "North East", "geography_code": "E12000001", "refresh_date": "2026-12-13T09:00:00Z"}]
    pts = ap_.lire_alertes_ukhsa(d)
    assert [p["valeur"] for p in pts] == [0.0, 2.0] and pts[0]["date"] == "2026-12-13"
    assert "alertes_sante_uk" in ap_.CATALOGUE
