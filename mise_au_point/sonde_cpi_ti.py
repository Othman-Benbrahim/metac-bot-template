"""Sonde : structure du fichier CPI 2025 de Transparency International (feuilles, lignes d'en-tête, 3 lignes de
données), pour remplacer Our World in Data qui n'a que 2024. robots.txt vérifié. Aucune écriture."""
import io
import urllib.robotparser

import httpx
import openpyxl

URL = "https://images.transparencycdn.org/images/CPI2025_Results.xlsx"
rp = urllib.robotparser.RobotFileParser("https://images.transparencycdn.org/robots.txt")
try:
    rp.read()
    print("robots.txt autorise :", rp.can_fetch("alphabet-situationnel", URL))
except Exception as e:
    print("robots.txt illisible :", type(e).__name__)
r = httpx.get(URL, timeout=60, follow_redirects=True, headers={"User-Agent": "alphabet-situationnel/1.0"})
print("http", r.status_code, "octets", len(r.content))
wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
for ws in wb.worksheets:
    print("== feuille", ws.title)
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i >= 7:
            break
        print([c for c in row[:12]])
