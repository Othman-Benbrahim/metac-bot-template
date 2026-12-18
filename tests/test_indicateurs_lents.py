"""Indicateurs lents (0.10.404)."""
import indicateurs_lents as il


def test_fourchette_suivante():
    x = [4.0 + 0.1 * ((-1) ** i) for i in range(40)]
    f = dict(il.fourchette_suivante(x))
    assert f[0.1] <= x[-1] <= f[0.9]


def test_reconnaissance():
    # 2026-12-18 : le mois demandé doit suivre la dernière valeur connue (prochaine publication seulement)
    import csv
    der = max(r["jour"] for r in csv.DictReader(open("registre/fred.csv", encoding="utf-8")) if r["serie"] == "UNRATE")
    a, m = int(der[:4]), int(der[5:7])
    mois = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
            "November", "December"]
    suivant = f"{mois[m % 12]} {a + m // 12}"
    assert il.fourchette_publication(f"What will the U.S. unemployment rate be for {suivant}?") is not None
    assert il.fourchette_publication(f"What will the U.S. unemployment rate be for {mois[m - 1]} {a}?") is None
    assert il.fourchette_publication("What will the Tokyo (Ku-area) core CPI year-on-year inflation rate be?") is None


def test_pas_de_confusion_entre_pays():
    assert il.fourchette_publication("What will Japan's core CPI year-over-year be, compared with the U.S.?") is None
