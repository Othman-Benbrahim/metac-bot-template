import zipfile

import collecte_acled as ca


def test_liens():
    html = ('<a href="/download/35300">Aggregated data on Africa</a> <a href="/about">About</a> '
            '<a href="https://acleddata.com/x/file.xlsx?v=1"><span>Middle East</span></a> <a href="/download/35300">dup</a>')
    assert ca.liens(html) == [("Aggregated data on Africa", "https://acleddata.com/download/35300"),
                              ("Middle East", "https://acleddata.com/x/file.xlsx?v=1")]


def test_colonnes_xlsx(tmp_path):
    f = tmp_path / "a.xlsx"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<si><t>WEEK</t></si><si><t>COUNTRY</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<sheetData><row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row><row><c><v>45000</v></c></row></sheetData></worksheet>')
    assert ca.colonnes_xlsx(f) == [["WEEK", "COUNTRY"], ["45000"]]


def test_sans_secrets(monkeypatch):
    monkeypatch.delenv("ACLED_EMAIL", raising=False)
    assert ca.connecter(None) == "ACLED_EMAIL ou ACLED_PASSWORD absent"


def test_sous_pages():
    html = '<a href="https://acleddata.com/aggregated/aggregated-data-africa">A</a><a href="/aggregated/x-y">B</a><a href="/aggregated/x-y">B</a>'
    assert ca.sous_pages(html) == ["https://acleddata.com/aggregated/aggregated-data-africa", "https://acleddata.com/aggregated/x-y"]
    assert ca.liens('<a href="/system/files/2026-12/Africa_aggregated.xlsx">f</a>')[0][1].endswith(".xlsx")


def _xlsx(f, lignes):
    import zipfile
    def cel(v):
        return f'<c t="inlineStr"><is><t>{v}</t></is></c>'
    rows = "".join("<row>" + "".join(cel(v) for v in l) + "</row>" for l in lignes)
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   f"<sheetData>{rows}</sheetData></worksheet>")


def test_series_et_adaptateur(tmp_path, monkeypatch):
    t = ["WEEK", "REGION", "COUNTRY", "ADMIN1", "EVENT_TYPE", "SUB_EVENT_TYPE", "EVENTS", "FATALITIES",
         "POPULATION_EXPOSURE", "DISORDER_TYPE"]
    _xlsx(tmp_path / "Middle-East_aggregated_data_up_to.xlsx", [t,
          ["42406", "ME", "Palestine", "Gaza", "Battles", "x", "3", "2", "0", "Political violence"],
          ["42406", "ME", "Palestine", "West Bank", "Protests", "x", "4", "0", "0", "Demonstrations"],
          ["2016-02-13", "ME", "Iran", "Tehran", "Battles", "x", "1", "0", "0", "Political violence"]])
    r = ca.series(tmp_path)
    assert r["pays"] == 2 and r["debut"] == "2016-02-06"
    import adaptateurs as ad
    import adaptateurs_sources_acled as aa
    monkeypatch.setattr(aa, "FICHIER", tmp_path / "series.csv")
    assert ad.lire("acled:Palestine:violence") == [("2016-02-06", 3.0)]
    assert ad.lire("acled:Palestine:manifestations") == [("2016-02-06", 4.0)]
    assert ad.lire("acled:Palestine+Iran:violence") == [("2016-02-06", 3.0), ("2016-02-13", 1.0)]
    monkeypatch.setattr(aa, "FICHIER", tmp_path / "absent.csv")
    assert ad.lire("acled:Palestine") == []
