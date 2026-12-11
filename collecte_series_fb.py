"""Historiques des séries des questions ForecastBench (FRED et DBnomics) pour l'essai préenregistré
preenregistrements/modeles-fondation-series.md (validé par l'auteur le 2026-12-11 à 20 h 42). Sources publiques,
robots.txt vérifié ; valeurs depuis le 2010-01-01 → registre/forecastbench/series.csv.gz (source, id, jour, valeur).
Une série déjà lue n'est pas relue (sauf --tout). Aucune donnée Metaculus.

    python collecte_series_fb.py
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import sys
import time
from pathlib import Path

import httpx

import politesse

DOSSIER = Path("registre") / "forecastbench"
SORTIE = DOSSIER / "series.csv.gz"
DEBUT = "2010-01-01"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
DBN = "https://api.db.nomics.world/v22/series/{p}/{d}/{s}?observations=1&format=json"


def identifiants() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {"fred": set(), "dbnomics": set()}
    for f in sorted(DOSSIER.glob("questions-*.jsonl.gz")):
        for l in gzip.open(f, "rt", encoding="utf-8"):
            x = json.loads(l)
            if x.get("source") in out:
                out[x["source"]].add(x["id"] if x["source"] == "fred" else x["url"])
    return out


def lire_fred(c: httpx.Client, sid: str) -> list[tuple[str, float]]:
    r = c.get(FRED, params={"id": sid, "cosd": DEBUT})
    r.raise_for_status()
    rows = list(csv.reader(io.StringIO(r.text)))
    out = []
    for x in rows[1:]:
        if len(x) >= 2 and x[1] not in ("", "."):
            try:
                out.append((x[0][:10], float(x[1])))
            except ValueError:
                pass
    return out


def lire_dbn(c: httpx.Client, url: str) -> list[tuple[str, float]]:
    p, d, s = url.rstrip("/").split("db.nomics.world/")[1].split("/", 2)
    r = c.get(DBN.format(p=p, d=d, s=s))
    r.raise_for_status()
    docs = r.json().get("series", {}).get("docs") or []
    if not docs:
        return []
    per, val = docs[0].get("period_start_day") or docs[0].get("period") or [], docs[0].get("value") or []
    out = []
    for j, v in zip(per, val):
        if isinstance(v, (int, float)) and str(j) >= DEBUT:
            out.append((str(j)[:10], float(v)))
    return out


def principal(tout: bool = False) -> int:
    deja: dict[tuple[str, str], list] = {}
    if SORTIE.exists() and not tout:
        for r in csv.DictReader(gzip.open(SORTIE, "rt", encoding="utf-8")):
            deja.setdefault((r["source"], r["id"]), []).append((r["jour"], float(r["valeur"])))
    ids = identifiants()
    print(f"FRED {len(ids['fred'])} séries, DBnomics {len(ids['dbnomics'])} ; déjà lues {len(deja)}")
    echecs = 0
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=120) as c:
        for src, f in (("fred", lire_fred), ("dbnomics", lire_dbn)):
            for sid in sorted(ids[src]):
                if (src, sid) in deja:
                    continue
                if src == "fred":
                    url = f"{FRED}?id={sid}"
                else:                                   # robots.txt de l'API réellement appelée (pas de la page web)
                    p_, d_, s_ = sid.rstrip("/").split("db.nomics.world/")[1].split("/", 2)
                    url = DBN.format(p=p_, d=d_, s=s_)
                if not politesse.autorise(c, url):
                    print("refusé par robots.txt :", url)
                    continue
                try:
                    deja[(src, sid)] = f(c, sid)
                except Exception as e:
                    echecs += 1
                    print(f"  échec {src} {sid} : {type(e).__name__}")
                time.sleep(1.0)
    with gzip.open(SORTIE, "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(["source", "id", "jour", "valeur"])
        for (src, sid), pts in sorted(deja.items()):
            for j, v in sorted(pts):
                w.writerow([src, sid, j, v])
    print(f"{len(deja)} séries écrites, {sum(len(v) for v in deja.values())} valeurs ; {echecs} échecs")
    return 0


if __name__ == "__main__":
    sys.exit(principal("--tout" in sys.argv))
