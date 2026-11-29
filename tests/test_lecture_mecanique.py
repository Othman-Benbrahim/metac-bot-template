

def test_terme_court_avec_majuscule_respecte_la_casse(monkeypatch):
    """2026-11-29 : « Fed » rattache Fed et FED, pas le verbe « fed » ; les sigles et mots en minuscules ne changent pas."""
    from mise_au_point import lecture_mecanique as lm
    monkeypatch.setattr(lm, "CASSE_NOMS_COURTS", True)
    _motif = lm._motif
    m = _motif("Fed")
    assert m.search("Fed holds rates") and m.search("FED HOLDS RATES")
    assert not m.search("What Rakesh Sharma fed Soviets in space")
    assert _motif("heat").search("Heat index may hit 42°C")
    assert _motif("IMF").search("IMF loan") and not _motif("IMF").search("imf loan")
