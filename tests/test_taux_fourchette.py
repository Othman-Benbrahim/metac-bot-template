"""Brique des rendements du Trésor (taux_fourchette.py), branchée le 2026-12-17."""
import taux_fourchette as tx


def test_reconnaissance_etroite():
    assert tx.serie_du_titre("What will the 10-year Treasury yield be on December 31, 2026?") == "DGS10"
    assert tx.serie_du_titre("What will the US 2-year Treasury yield close at on Jan 15, 2027?") == "DGS2"
    assert tx.serie_du_titre("What will the 30-year U.S. Treasury yield be at the end of 2026?") == "DGS30"
    for t in ("What will be the Japanese 10Y Bond Yield on December 30, 2026?",
              "What will the high yield be at the U.S. Treasury's 30-year bond reopening auction on December 10, 2026?",
              "What will be the ending value of the ICE BofA US High Yield Option-Adjusted Spread?",
              "What will the 2-year/10-year Treasury yield spread be on Dec 31?",
              "What will the 10-year TIPS real yield be on Dec 31?",
              "How many basis points will the 10-year Treasury yield rise between Dec 1 and Dec 31?",
              "What will be the highest 10-year Treasury yield in December 2026?",
              "What will Australia's 10-year Treasury bond yield be on Dec 31?",
              "What will the Treasury General Account balance be?"):
        assert tx.serie_du_titre(t) is None, t


def test_fourchette_normale_et_horizon(monkeypatch):
    import seuils_prix as sp
    pts = [(f"2026-11-{d:02d}", 4.0 + 0.01 * (d % 3)) for d in range(1, 31)] + [(f"2026-12-{d:02d}", 4.1) for d in range(1, 12)]
    monkeypatch.setattr(sp, "series", lambda: {"DGS10": pts})
    f = tx.fourchette("What will the 10-year Treasury yield be on December 18, 2026?", "2026-12-12", "2026-12-18")
    assert f and f["dernier_prix"] == 4.1 and f["date_prix"] == "2026-12-11"
    q = dict(f["percentiles"])
    assert q[0.1] < 4.1 < q[0.9] and abs((q[0.9] - 4.1) - (4.1 - q[0.1])) < 1e-9
    assert tx.fourchette("What will the 10-year Treasury yield be on March 31, 2027?", "2026-12-12", "2027-03-31") is None
    assert tx.fourchette("What will the 10-year Treasury yield be on December 18, 2026?", "2026-12-20", "2026-12-28") is None
    # bornes en points de base : la question ne porte pas sur le niveau en pour cent
    assert tx.fourchette("What will the 10-year Treasury yield be on December 18, 2026?", "2026-12-12", "2026-12-18",
                         350, 500) is None
    assert tx.fourchette("What will the 10-year Treasury yield be on December 18, 2026?", "2026-12-12", "2026-12-18",
                         3.0, 6.0) is not None
