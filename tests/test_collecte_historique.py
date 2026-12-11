import csv

import adaptateurs as ad
import collecte_historique as ch


def test_compter_firms(tmp_path):
    f = tmp_path / "f.csv"
    f.write_text("latitude,longitude,acq_date,confidence\n1,2,2019-03-01,h\n1,2,2019-03-01,n\n1,2,2019-03-02,l\n", encoding="utf-8")
    det, forte = ch.compter_firms(str(f))
    assert det == {"2019-03-01": 2, "2019-03-02": 1} and forte == {"2019-03-01": 1}


def test_adaptateurs_completes_par_l_historique(tmp_path):
    (tmp_path / "feux.csv").write_text("pays,jour,detections,forte_confiance\nUA,2026-06-01,5,1\n", encoding="utf-8")
    (tmp_path / "feux-historique.csv").write_text("pays,jour,detections,forte_confiance\nUA,2019-01-01,0,0\n"
                                                  "UA,2026-06-01,99,9\n", encoding="utf-8")
    assert ad.lire("feux:UA", tmp_path) == [("2019-01-01", 0.0), ("2026-06-01", 5.0)]       # le jour l'emporte
    with (tmp_path / "ooni-censure.csv").open("w", encoding="utf-8", newline="") as h:
        csv.writer(h).writerows([["pays", "jour", "test", "mesures", "anomalies", "confirmees"], ["UA", "2026-06-01", "signal", 10, 1, 0]])
    with (tmp_path / "ooni-historique.csv").open("w", encoding="utf-8", newline="") as h:
        csv.writer(h).writerows([["pays", "jour", "test", "mesures", "anomalies", "confirmees"],
                                 ["UA", "2018-05-01", "signal", 4, 2, 0], ["UA", "2026-06-01", "signal", 100, 100, 0]])
    assert ad.lire("ooni:UA", tmp_path) == [("2018-05-01", 0.5), ("2026-06-01", 0.1)]


def test_pays_carte():
    assert "UA" in ch.pays_carte("feux") and "IR" in ch.pays_carte("ooni")
