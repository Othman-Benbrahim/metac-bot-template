"""Sonde : structure du fichier CPI 2025 de Transparency International (feuilles, dimensions, premières lignes), pour
remplacer Our World in Data qui n'a que 2024. robots.txt lu comme politesse.autorise (absent ou refusé = rien
d'interdit ; présent = respecté, et rien n'est téléchargé s'il interdit). Aucune écriture."""
import io
import sys
import urllib.robotparser

import httpx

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
import zipfile
z = zipfile.ZipFile(io.BytesIO(r.content))
print("parties :", [n for n in z.namelist() if n.startswith("xl/") and n.count("/") <= 2][:30])
from python_calamine import CalamineWorkbook
wb = CalamineWorkbook.from_filelike(io.BytesIO(r.content))
print("feuilles :", wb.sheet_names)
for nom in wb.sheet_names:
    rows = wb.get_sheet_by_name(nom).to_python()
    print("== feuille", repr(nom), "lignes", len(rows))
    n = 0
    for row in rows:
        if any(c not in (None, "") for c in row):
            print([c for c in row[:10]])
            n += 1
        if n >= 6:
            break
