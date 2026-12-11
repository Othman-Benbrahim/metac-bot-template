import io
import zipfile

import collecte_juges_humeur as cj


def _zip(tmp_path):
    p = tmp_path / "e.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("EOIR Case Data/tblLookUp_Appln.csv", "strcode\tstrdescription\nASYL\tAsylum\nWCAT\tCAT\n")
        z.writestr("EOIR Case Data/tbl_Court_Appln.csv",
                   "IDNPROCEEDING\tIDNCASE\tAPPL_CODE\tAPPL_DEC\n1\t1\tASYL\tG\n2\t2\tASYL\tD\n3\t3\tASYL\tW\n4\t4\tWCAT\tG\n5\t5\tASYL\tD\n")
        z.writestr("EOIR Case Data/tblLookupBaseCity.csv", "BASE_CITY_CODE\tBASE_CITY\tBASE_STATE\nNYC\tNew York\tNY\n")
        z.writestr("EOIR Case Data/b_tblProceeding.csv",
                   "IDNPROCEEDING\tIJ_CODE\tCOMP_DATE\tBASE_CITY_CODE\n1\tJ1\t2021-03-15 00:00:00.000\tNYC\n"
                   "2\tJ1\t2021-03-13 00:00:00.000\tNYC\n3\tJ1\t2021-03-16\tNYC\n5\tJ2\t2019-01-02\tNYC\n")
    return p


def test_extraire(tmp_path):
    out, info = cj.extraire(_zip(tmp_path))
    assert out == [("2021-03-15", "J1", "NEW YORK", "NY", 1)]          # samedi, retrait et 2019 écartés
    assert info["valeurs_appl_dec_asyl"] == {"D": 2, "G": 1, "W": 1}


def test_station_et_nfl():
    st = [("USC00300001", "NY", "NEW YORK AVE V BROOKLYN"), ("USW00094728", "NY", "NEW YORK CNTRL PK TWR")]
    assert cj.choisir_station("New York", "NY", st, {"USC00300001": 1, "USW00094728": 1}) == "USW00094728"
    assert cj.choisir_station("Albany", "NY", st, {}) is None
    t = "game_id,gameday,home_team,away_team,home_score,away_score\nx,2021-09-12,NYG,DEN,13,27\ny,2019-09-08,NYG,DAL,1,2\n"
    assert cj.resultats_nfl(t) == [("2021-09-12", "NYG", "defaite"), ("2021-09-12", "DEN", "victoire")]
    assert cj.jour_eoir("03/15/2021") == "2021-03-15"
