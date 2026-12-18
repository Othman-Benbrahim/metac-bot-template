import collecte_fond_structurel as f


def test_pays_reels_ecarte_les_agregats():
    js = [{}, [{"id": "FRA", "region": {"value": "Europe & Central Asia"}},
               {"id": "WLD", "region": {"value": "Aggregates"}}, {"id": "EUU", "region": {"value": "Aggregates"}}]]
    assert f.pays_reels(js) == {"FRA"}


def test_lire_wgi_garde_les_pays_et_les_valeurs():
    js = [{}, [{"countryiso3code": "FRA", "date": "2024", "value": 71.234},
               {"countryiso3code": "WLD", "date": "2024", "value": 50.0},
               {"countryiso3code": "SOM", "date": "2024", "value": None}]]
    assert f.lire_wgi(js, {"FRA", "SOM"}) == {"FRA": (71.2, 2024)}


def test_lire_cpi_derniere_annee_sans_agregats():
    texte = "entity,code,year,cpi_score\nFrance,FRA,2024,67\nFrance,FRA,2025,69\nWorld,OWID_WRL,2025,43\nX,,2025,1\n"
    assert f.lire_cpi(texte) == {"FRA": (69.0, 2025)}


def test_assembler_gouvernance_seulement_si_six_scores():
    wgi = {k: {"FRA": (60.0, 2024)} for k in f.WGI}
    wgi["va"]["SOM"] = (10.0, 2024)
    p = f.assembler(wgi, {"FRA": (69.0, 2025)})
    assert p["FRA"]["gouvernance"] == 60.0 and p["FRA"]["cpi"] == {"score": 69.0, "annee": 2025}
    assert p["SOM"]["gouvernance"] is None and p["SOM"]["cpi"] is None


def test_lire_cpi_ti_et_fusion():
    import io
    import zipfile

    import collecte_fond_structurel as cf
    wb = ('<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          '<sheet name="CPI2025" sheetId="1" r:id="rId1"/></sheets></workbook>')
    rels = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>')
    ss = ('<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>ISO3</t></si>'
          '<si><t>CPI 2025 score</t></si><si><t>DNK</t></si><si><t>Titre</t></si></sst>')
    sh = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
          '<row r="1"><c r="A1" t="s"><v>3</v></c></row>'
          '<row r="3"><c r="B3" t="s"><v>0</v></c><c r="D3" t="s"><v>1</v></c></row>'
          '<row r="4"><c r="B4" t="s"><v>2</v></c><c r="D4"><v>89</v></c></row></sheetData></worksheet>')
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", rels)
        z.writestr("xl/sharedStrings.xml", ss)
        z.writestr("xl/worksheets/sheet1.xml", sh)
    ti = cf.lire_cpi_ti(b.getvalue(), 2025)
    assert ti == {"DNK": (89.0, 2025)}
    assert cf.fusionner_cpi({"DNK": (90.0, 2024), "FRA": (67.0, 2024)}, ti) == {"DNK": (89.0, 2025), "FRA": (67.0, 2024)}


def test_lire_xlsx_format_strict():
    import io
    import zipfile

    import collecte_fond_structurel as cf
    M = "http://purl.oclc.org/ooxml/spreadsheetml/main"
    R = "http://purl.oclc.org/ooxml/officeDocument/relationships"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{M}" xmlns:r="{R}"><sheets><sheet name="CPI2025" sheetId="1" '
                                      'r:id="rId7"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                                                 'relationships"><Relationship Id="rId7" Target="/xl/worksheets/s1.xml" '
                                                 'Type="x"/></Relationships>')
        z.writestr("xl/worksheets/s1.xml", f'<worksheet xmlns="{M}"><sheetData><row r="3"><c r="B3" t="inlineStr"><is><t>'
                                           'ISO3 </t></is></c><c r="D3" t="inlineStr"><is><t>CPI 2025 score</t></is></c>'
                                           '</row><row r="4"><c r="B4" t="inlineStr"><is><t>FIN</t></is></c><c r="D4">'
                                           '<v>88</v></c></row></sheetData></worksheet>')
    assert cf.lire_cpi_ti(b.getvalue(), 2025) == {"FIN": (88.0, 2025)}
