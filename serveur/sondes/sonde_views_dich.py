"""Sonde : définition de la colonne « dich » de VIEWS dans la documentation (wiki prio-data/views_api), avant le calcul
de l'étalon (préenregistrement etalon-views.md). Affiche seulement les lignes qui en parlent."""
import re
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as d:
    subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/prio-data/views_api.wiki.git", d], check=True)
    for f in sorted(Path(d).rglob("*.md")):
        for i, l in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            if re.search(r"dich|threshold|25 (battle|fatal|death)|binary", l, re.I):
                print(f.name, i, l.strip()[:300])
