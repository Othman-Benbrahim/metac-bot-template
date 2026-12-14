import io
from datetime import datetime

import pytest

import collecte_gscpi as g


def test_lire_xlsx_garde_la_feuille_de_donnees():
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Notes"])
    ws2 = wb.create_sheet("GSCPI")
    ws2.append(["N", "Date", "GSCPI"])
    for m in range(1, 13):
        ws2.append([m, datetime(2020, m, 1), m / 10])          # une colonne d'index avant la date
    f = io.BytesIO()
    wb.save(f)
    v = g.lire_xlsx(f.getvalue())
    assert len(v) == 12 and v[0] == ("2020-01", 0.1) and v[-1] == ("2020-12", 1.2)


def test_trouver_lien():
    assert g.trouver_lien('<a href="/medialibrary/x/gscpi_data.xlsx">') == "https://www.newyorkfed.org/medialibrary/x/gscpi_data.xlsx"
    assert g.trouver_lien("<p>rien</p>") is None


def test_dates_en_texte():
    assert g.date_texte("31-Jan-1998").month == 1 and g.date_texte("1998-01-31").year == 1998
    assert g.date_texte("GSCPI") is None and g.nombre("0.53") == 0.53 and g.nombre("n/a") is None
