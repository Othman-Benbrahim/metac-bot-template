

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
        {"title": "Bird flu: premises near Little Waltham, Chelmsford, Essex (AIV2026/42)",
         "public_timestamp": "2026-12-10T08:00:00Z",
         "description": "HPAI H5N1 was confirmed in other captive birds on 9 December 2026."}]}
    pts = ap_.lire_cas_animaux(d)
    assert [p["date"] for p in pts] == ["2026-12-09", "2026-12-11"]
    assert "AIV2026/44" in pts[1]["titre"] and "volailles commerciales" in pts[1]["titre"] and "H5N1" in pts[1]["titre"]
    assert "autres oiseaux captifs" in pts[0]["titre"]
    assert "maladies_animales_angleterre" in ap_.CATALOGUE
