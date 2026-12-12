"""Sources repérées dans osint-catalog : CCC (résumé mensuel) et sanctions britanniques (désignations par mois)."""
import adaptateurs as ad
import collecte_osint_catalog as co


def test_ccc_resume_et_adaptateur(tmp_path):
    par = {}
    co.resumer_ccc([{"date": "2025-01-03", "size_mean": "1500"}, {"date": "2025-01-20", "size_low": "50"},
                    {"date": "2025-02-01", "size_mean": ""}, {"date": "x"}], par)
    assert par == {"2025-01": [2, 1], "2025-02": [1, 0]}
    (tmp_path / "ccc-manifestations.csv").write_text("mois,evenements,grands\n2025-01,2,1\n2025-02,1,0\n2025-03,5,0\n",
                                                    encoding="utf-8")
    assert ad.ADAPTATEURS["ccc"](tmp_path) == [("2025-01-15", 2.0), ("2025-02-15", 1.0)]
    assert ad.ADAPTATEURS["ccc"](tmp_path, "grands") == [("2025-01-15", 1.0), ("2025-02-15", 0.0)]


def test_sanctions_uk(tmp_path):
    texte = ("Report Date: 11/12/2026\n"
             "Last Updated,Unique ID,Name 6,Regime Name,Date Designated\n"
             "01/12/2026,RUS0001,A,Russia,05/01/2025\n"
             "01/12/2026,RUS0001,A alias,Russia,05/01/2025\n"
             "01/12/2026,RUS0002,B,Russia,20/03/2025\n"
             "01/12/2026,IRN0001,C,Iran,10/01/2025\n"
             "01/12/2026,RUS0003,D,Russia,01/05/2025\n")
    D = co.designations_uk(texte)
    assert D == {("2025-01", "Russia"): 1, ("2025-03", "Russia"): 1, ("2025-01", "Iran"): 1, ("2025-05", "Russia"): 1}
    with open(tmp_path / "sanctions-uk.csv", "w", encoding="utf-8") as h:
        h.write("mois,regime,designations\n" + "".join(f"{m},{r},{n}\n" for (m, r), n in sorted(D.items())))
    assert ad.ADAPTATEURS["sanctions_uk"](tmp_path, "Russia") == [("2025-01-15", 1.0), ("2025-02-15", 0.0),
                                                                  ("2025-03-15", 1.0), ("2025-04-15", 0.0)]


def test_separateur_lu_sur_l_entete(tmp_path):
    f = tmp_path / "ccc_compiled.tab"
    f.write_text("date,size_mean\n2021-05-01,2000\n", encoding="utf-8")
    assert list(co._ouvrir_tableau(f)) == [{"date": "2021-05-01", "size_mean": "2000"}]
    g = tmp_path / "x.csv"
    g.write_text("date\tsize_mean\n2021-05-01\t10\n", encoding="utf-8")
    assert list(co._ouvrir_tableau(g)) == [{"date": "2021-05-01", "size_mean": "10"}]
