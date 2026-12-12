"""Alertes aériennes en Ukraine, heures par oblast et par jour (2026-12-12, accord de l'auteur : « pour les sources on
exploite osint-catalog, s'il y a des choses intéressantes à en tirer » ; source repérée dans le catalogue
portolan-mirrors/osint-catalog).

Source : Vadimkin/ukrainian-air-raid-sirens-dataset (GitHub, licence MIT, mise à jour quotidienne), fichier
datasets/official_data_en.csv : une ligne par intervalle d'alerte officielle (oblast, raion ou hromada ; début, fin, UTC),
depuis le 2022-03-15. Lecture par `git clone --depth 1` dans /tmp (pas de page web), dépôt supprimé ensuite.

Mesure : pour chaque oblast et chaque jour (UTC), heures sous alerte = longueur de l'UNION des intervalles de toutes les
unités de l'oblast (oblast, raion, hromada), coupée au jour. L'union garde la mesure comparable avant et après
décembre 2025, quand la source passe surtout aux raions et hromadas. Jours sans alerte : 0. Les deux alertes permanentes
non documentées (Louhansk depuis 2022-04-04, Crimée depuis 2022-12-10) sont exclues par la source elle-même.
Limite connue : depuis décembre 2025, une alerte sur un seul raion compte pour l'oblast entier ; les heures peuvent donc
monter un peu à partir de cette date sans que la menace ait changé (rupture possible de la série).

Sortie : registre/alertes-ukraine.csv.gz (oblast, jour, heures). Rien n'entre dans le bot.
    uv run python collecte_alertes_ukraine.py
"""
from __future__ import annotations

import csv
import gzip
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DEPOT = "https://github.com/Vadimkin/ukrainian-air-raid-sirens-dataset"
FICHIER = "datasets/official_data_en.csv"
SORTIE = Path("registre/alertes-ukraine.csv.gz")


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s.strip()).astimezone(timezone.utc)


def intervalles(lignes) -> dict[str, list[tuple[datetime, datetime]]]:
    par = {}
    for r in lignes:
        if not r.get("oblast") or not r.get("started_at") or not r.get("finished_at"):
            continue
        try:
            a, b = _dt(r["started_at"]), _dt(r["finished_at"])
        except ValueError:
            continue
        if b > a:
            par.setdefault(r["oblast"].strip(), []).append((a, b))
    return par


def union(iv: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def heures_par_jour(par: dict[str, list[tuple[datetime, datetime]]]) -> dict[tuple[str, str], float]:
    if not par:
        return {}
    d0 = min(a for iv in par.values() for a, _ in iv).date()
    d1 = max(b for iv in par.values() for _, b in iv).date()
    out = {}
    for ob, iv in par.items():
        h = {}
        for a, b in union(iv):
            j = a.date()
            while j <= b.date():
                debut = max(a, datetime(j.year, j.month, j.day, tzinfo=timezone.utc))
                fin = min(b, datetime(j.year, j.month, j.day, tzinfo=timezone.utc) + timedelta(days=1))
                if fin > debut:
                    h[j] = h.get(j, 0.0) + (fin - debut).total_seconds() / 3600
                j += timedelta(days=1)
        j = d0
        while j <= d1:
            out[(ob, j.isoformat())] = round(min(24.0, h.get(j, 0.0)), 4)
            j += timedelta(days=1)
    return out


def ecrire(H: dict[tuple[str, str], float], f: Path = SORTIE) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "wt", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["oblast", "jour", "heures"])
        for (ob, j), v in sorted(H.items()):
            w.writerow([ob, j, v])


def principal() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="alertes-ukraine-"))
    try:
        subprocess.run(["git", "clone", "-q", "--depth", "1", DEPOT, str(tmp / "d")], check=True, timeout=600)
        with open(tmp / "d" / FICHIER, encoding="utf-8") as h:
            par = intervalles(csv.DictReader(h))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    H = heures_par_jour(par)
    ecrire(H)
    jours = sorted({j for _, j in H})
    print(f"alertes Ukraine : {len(par)} oblasts, {len(jours)} jours ({jours[0] if jours else '-'} → "
          f"{jours[-1] if jours else '-'}), {len(H)} valeurs")
    return 0 if H else 1


if __name__ == "__main__":
    sys.exit(principal())
