"""Puits de données (2026-11-27)."""
from datetime import date

import puits


def test_ajouter_et_chercher(tmp_path):
    n = puits.ajouter([
        {"jour": "2026-11-20", "lien": "https://www.reuters.com/a", "titre": "Ukraine and Russia agree ceasefire talks",
         "famille": "monde", "pays": {"UA", "RU"}, "noms": ["Zelensky", "Putin"]},
        {"jour": "2026-11-25", "lien": "https://apnews.com/b", "titre": "Fed holds rates steady", "famille": "economie"},
        {"jour": "2026-12-05", "lien": "https://x.org/c", "titre": "Ceasefire collapses in Ukraine", "famille": "monde"},
        {"jour": "2026-11-21", "lien": "", "titre": "sans lien"},
    ], tmp_path)
    assert n == 3
    r = puits.chercher("Ukraine ceasefire Putin", date(2026, 11, 27), dossier=tmp_path)
    assert [x["d"] for x in r] == ["reuters.com"]            # l'article du 5 décembre est après la date : exclu
    assert "texte" not in r[0] and r[0]["u"] == "https://www.reuters.com/a"


def test_titre_entites_html_decodees(tmp_path):
    import puits
    puits.ajouter([{"jour": "2026-11-28", "lien": "https://a/1", "titre": "S&#xE9;n&#xE9;gal-Maroc &amp; CAF"}], tmp_path)
    r = puits.charger(__import__("datetime").date(2026, 11, 28), __import__("datetime").date(2026, 11, 28), tmp_path)
    assert r[0]["t"] == "Sénégal-Maroc & CAF"


def test_normaliser():
    import puits
    r = puits.normaliser({"j": "2026-11-28", "u": "https://www.bbc.co.uk/x", "t": "x", "d": "bbc.co.uk",
                          "n": ["Green", "Airbus A350’s", "Espagne", "Russian", "Warum Lola Weippert", "Putin"],
                          "p": ["FR"]})
    assert r["n"] == ["Airbus A350", "Lola Weippert", "Putin"]
    assert r["p"] == ["ES", "FR", "RU"]
    assert r["type"] == "media_public"
