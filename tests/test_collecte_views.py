"""VIEWS (étalon seulement) : lecture du tableau des publications, mois VIEWS, colonnes « main »."""
import collecte_views as cv


def test_publications_et_lignes():
    md = ("| fatalities003_2026_10_t01      | fatalities       |  003            | 2026-10           | 2026-11 - 2029-10    | 2026-11-27   | [Codebook](x)\n"
          "| fatalities003_2026_11_t01      | fatalities       |  003            | 2026-11           | 2026-12 - 2029-11    | End of Dec   | [Codebook TBC]()\n")
    assert cv.publications(md) == [{"publication": "fatalities003_2026_10_t01", "donnees_jusqu_a": "2026-10",
                                    "sortie": "2026-11-27"}]
    assert cv.mois_de(1) == "1980-01" and cv.mois_de(564) == "2026-12"
    rows = [{"isoab": "UKR", "month_id": 564, "main_mean": 812.5, "main_dich": 0.97, "country_id": 237, "name": "x"},
            {"month_id": 564, "main_mean": 1.0}]
    assert cv.lignes(rows) == [("UKR", "2026-12", "main_mean", 812.5), ("UKR", "2026-12", "main_dich", 0.97)]
