"""Données de l'essai préenregistré marches-humeur (preenregistrements/marches-humeur.md, validé par l'auteur le
2026-12-11 à 7 h 24). Trois fichiers, réécrits à chaque passage, sans clé :
  - registre/humeur-meteo.csv (point, jour, pluie_mm) : pluie quotidienne NOAA GHCN-Daily (bucket public AWS
    noaa-ghcn-pds, comme collecte_meteo.py) à Central Park (New York) et à Tokyo, depuis 1990 ;
  - registre/humeur-indices.csv (serie, jour, valeur) : NASDAQ Composite, Nikkei 225 et S&P 500 sur FRED depuis 1990
    (FRED ne publie le S&P 500 que sur dix ans) ;
  - registre/humeur-japon-tirs.csv : séances de tirs au but du Japon (même base : un nul suivi de tirs perdus est une
    élimination) ;
  - registre/humeur-japon-matchs.csv : matchs de l'équipe du Japon (base ouverte martj42/international_results sur
    GitHub ; date, adversaire, score, compétition, lieu neutre). Ni texte d'article ni cote.
robots.txt vérifié pour chaque site (politesse.autorise).
"""
from __future__ import annotations

import csv
import io
import os
import sys
import time
from pathlib import Path

import httpx

import politesse

REG = Path(os.environ.get("ALPHABET_REGISTRE", "registre"))
DEBUT = "1990-01-01"
STATIONS = {"new_york": "USW00094728", "tokyo": "JA000047662"}
GHCN = "https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/{}.csv"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"
SERIES = ("NASDAQCOM", "NIKKEI225", "SP500")
MATCHS = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
TIRS = "https://raw.githubusercontent.com/martj42/international_results/master/shootouts.csv"   # tirs au but


def pluies(texte: str) -> list[tuple[str, float]]:
    """Lignes PRCP d'un fichier GHCN par station (ID,DATE,ELEMENT,DATA_VALUE,M_FLAG,Q_FLAG,S_FLAG,OBS_TIME), en mm ;
    valeurs à drapeau de qualité écartées."""
    out = []
    for r in csv.reader(io.StringIO(texte)):
        if len(r) < 6 or r[2] != "PRCP" or not r[1].isdigit() or r[5].strip():
            continue
        j = f"{r[1][:4]}-{r[1][4:6]}-{r[1][6:8]}"
        if j < DEBUT:
            continue
        try:
            out.append((j, int(r[3]) / 10))
        except ValueError:
            continue
    return out


def valeurs_fred(texte: str) -> list[tuple[str, float]]:
    out = []
    for r in csv.reader(io.StringIO(texte)):
        if len(r) >= 2 and r[0][:4].isdigit():
            try:
                out.append((r[0], float(r[1])))
            except ValueError:
                pass
    return out


def matchs_japon(texte: str) -> list[dict]:
    rd = csv.DictReader(io.StringIO(texte))
    return [r for r in rd if "Japan" in (r.get("home_team"), r.get("away_team")) and (r.get("date") or "") >= DEBUT]


def ecrire(nom: str, entete: list[str], lignes: list) -> None:
    REG.mkdir(parents=True, exist_ok=True)
    with (REG / nom).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(entete)
        w.writerows(lignes)


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=120, follow_redirects=True) as c:
        L = []
        for point, st in STATIONS.items():
            u = GHCN.format(st)
            if not politesse.autorise(c, u):
                print(f"::warning::GHCN refusé par robots.txt ({point})")
                continue
            try:
                r = c.get(u)
                r.raise_for_status()
                v = pluies(r.text)
            except Exception as e:
                v = []
                print(f"::warning::GHCN {point} : {type(e).__name__}")
            L += [(point, j, x) for j, x in v]
            print(f"pluie {point} : {len(v)} jours", flush=True)
            time.sleep(2)
        if L:
            ecrire("humeur-meteo.csv", ["point", "jour", "pluie_mm"], L)
        L = []
        if politesse.autorise(c, FRED):
            for s in SERIES:
                try:
                    r = c.get(FRED, params={"id": s, "cosd": DEBUT})
                    r.raise_for_status()
                    v = valeurs_fred(r.text)
                except Exception as e:
                    v = []
                    print(f"::warning::FRED {s} : {type(e).__name__}")
                L += [(s, j, x) for j, x in v]
                print(f"{s} : {len(v)} jours" + (f" depuis {v[0][0]}" if v else ""), flush=True)
                time.sleep(2)
        if L:
            ecrire("humeur-indices.csv", ["serie", "jour", "valeur"], L)
        if politesse.autorise(c, MATCHS):
            try:
                r = c.get(MATCHS)
                r.raise_for_status()
                M = matchs_japon(r.text)
                cles = ["date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral"]
                ecrire("humeur-japon-matchs.csv", cles, [[m.get(k, "") for k in cles] for m in M])
                print(f"matchs du Japon : {len(M)}")
            except Exception as e:
                print(f"::warning::matchs : {type(e).__name__}")
            try:
                r = c.get(TIRS)
                r.raise_for_status()
                T = matchs_japon(r.text)
                cles = ["date", "home_team", "away_team", "winner"]
                ecrire("humeur-japon-tirs.csv", cles, [[m.get(k, "") for k in cles] for m in T])
                print(f"tirs au but du Japon : {len(T)}")
            except Exception as e:
                print(f"::warning::tirs au but : {type(e).__name__}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
