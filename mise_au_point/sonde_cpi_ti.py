"""Sonde : structure du fichier CPI 2025 de Transparency International (feuilles, dimensions, premières lignes), pour
remplacer Our World in Data qui n'a que 2024. robots.txt lu comme politesse.autorise (absent ou refusé = rien
d'interdit ; présent = respecté, et rien n'est téléchargé s'il interdit). Aucune écriture."""
import io
import sys
import urllib.robotparser

import httpx
import openpyxl

UA = "alphabet-situationnel/1.0"
URL = "https://images.transparencycdn.org/images/CPI2025_Results.xlsx"
rr = httpx.get("https://images.transparencycdn.org/robots.txt", timeout=30, follow_redirects=True, headers={"User-Agent": UA})
if rr.status_code == 200:
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(rr.text.splitlines())
    ok = rp.can_fetch(UA, URL)
else:
    ok = True                      # pas de robots.txt lisible (http %d) : rien d'interdit
print("robots.txt : http", rr.status_code, "| autorisé :", ok)
if not ok:
    sys.exit(0)
r = httpx.get(URL, timeout=60, follow_redirects=True, headers={"User-Agent": UA})
print("http", r.status_code, "octets", len(r.content))
wb = openpyxl.load_workbook(io.BytesIO(r.content), data_only=True)
for ws in wb.worksheets:
    print("== feuille", repr(ws.title), "dimensions", ws.dimensions, "lignes", ws.max_row, "colonnes", ws.max_column)
    n = 0
    for row in ws.iter_rows(values_only=True):
        if any(c is not None for c in row):
            print([c for c in row[:10]])
            n += 1
        if n >= 6:
            break
