import json
from datetime import date

import depots_sec as ce

IDX = """Description:           Daily Index of EDGAR Dissemination Feed by Form Type
Last Data Received:    December 7, 2026
Form Type   Company Name                                                  CIK         Date Filed  File Name
---------------------------------------------------------------------------------------------------------------------------------------------
10-K             ACME CORP                                                     1234567     20261207    edgar/data/1234567/0001234567-26-000001.txt
S-1              SPACE EXPLORATION TECHNOLOGIES CORP                           1181412     20261207    edgar/data/1181412/0001181412-26-000010.txt
S-1/A            OTHER CO                                                      7654321     20261207    edgar/data/7654321/0007654321-26-000002.txt
SC TO-T          BIG BUYER INC                                                 1111111     20261207    edgar/data/1111111/0001111111-26-000003.txt
DEFM14A          TARGET  HOLDINGS   LTD                                        2222222     2026-12-07  edgar/data/2222222/0002222222-26-000004.txt
"""


def test_analyser():
    D = ce.analyser(IDX)
    assert [d["forme"] for d in D] == ["S-1", "SC TO-T", "DEFM14A"]      # 10-K et amendement écartés
    assert D[0]["societe"] == "SPACE EXPLORATION TECHNOLOGIES CORP" and D[0]["date"] == "2026-12-07"
    assert D[0]["lien"] == "https://www.sec.gov/Archives/edgar/data/1181412/0001181412-26-000010.txt"
    assert D[2]["societe"] == "TARGET HOLDINGS LTD"


def test_url_et_jours():
    assert ce.url_index(date(2026, 12, 7)).endswith("/daily-index/2026/QTR4/form.20261207.idx")
    assert ce.url_index(date(2027, 1, 4)).endswith("/2027/QTR1/form.20270104.idx")
    J = ce.jours_a_lire(date(2026, 12, 8), {"2026-12-04"})          # mardi : lundi 7, puis 3, 2, 1 déc. (pas le 4, lu)
    assert J == [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 7)]


def test_ua(monkeypatch):
    monkeypatch.delenv("SEC_CONTACT_EMAIL", raising=False)
    assert ce.ua() is None
    monkeypatch.setenv("SEC_CONTACT_EMAIL", "contact@exemple.org")
    assert ce.ua().endswith("contact@exemple.org")


def test_documents(tmp_path):
    f = tmp_path / "e.json"
    f.write_text(json.dumps({"depots": {"https://www.sec.gov/Archives/x.txt": {
        "forme": "S-1", "societe": "SPACEX", "cik": "1", "date": "2026-12-07"}}}))
    assert ce.documents(f) == [{"lien": "https://www.sec.gov/Archives/x.txt", "titre": "SPACEX : dossier d'introduction "
                                "en Bourse (S-1)", "date": "2026-12-07", "source": "SEC EDGAR", "genre": "officiel"}]
    assert ce.documents(tmp_path / "absent.json") == []
