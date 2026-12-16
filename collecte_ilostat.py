"""Chômage par pays (OIT, ILOSTAT) : taux de chômage total (15 ans et plus) et des jeunes (15-24 ans).

2026-12-16 : branché à la demande de l'auteur (11 h 43, « Branche ça »), après la sonde du matin (API rplumber de
l'OIT accessible, robots.txt absent donc autorisé). Licence : données de l'OIT, CC BY 4.0 (citer « ILOSTAT, OIT »).

Indicateurs (tous les pays, deux sexes confondus) :
- UNE_DEAP_SEX_AGE_RT_A : estimations modélisées de l'OIT, annuelles (comparables entre pays, avec projections) ;
- UNE_DEA1_SEX_AGE_RT_Q et UNE_DEA1_SEX_AGE_RT_M : chiffres nationaux trimestriels et mensuels, quand le pays les publie.
Un indicateur qui ne répond pas est sauté et signalé, les autres sont gardés.
Sortie : registre/ilostat.csv (indicateur, frequence, age, pays, periode AAAA-MM-01, valeur, statut).
"""
from __future__ import annotations

import csv
import io
import re
import sys
import time
from pathlib import Path

import httpx

import politesse

SORTIE = Path("registre/ilostat.csv")
BASE = "https://rplumber.ilo.org/data/indicator/?id={}&format=.csv"
INDICATEURS = {"UNE_DEAP_SEX_AGE_RT_A": "A", "UNE_DEA1_SEX_AGE_RT_Q": "Q", "UNE_DEA1_SEX_AGE_RT_M": "M"}
AGES = {"AGE_YTHADULT_YGE15": "total", "AGE_YTHADULT_Y15-24": "jeunes"}
CITATION = "ILOSTAT, Organisation internationale du Travail, CC BY 4.0"


def periode(t: str) -> str | None:
    """« 2025 » → 2025-01-01 ; « 2025Q3 » → 2025-07-01 ; « 2025M03 » → 2025-03-01."""
    if re.fullmatch(r"\d{4}", t):
        return f"{t}-01-01"
    m = re.fullmatch(r"(\d{4})Q([1-4])", t)
    if m:
        return f"{m.group(1)}-{3 * int(m.group(2)) - 2:02d}-01"
    m = re.fullmatch(r"(\d{4})M(\d{2})", t)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}-{m.group(2)}-01"
    return None


def lire(texte: str, indicateur: str, freq: str) -> list[dict]:
    """Garde les deux sexes confondus et les deux tranches d'âge ; une ligne par (pays, âge, période).
    Plusieurs sources nationales pour la même période : la première rencontrée est gardée (ordre de l'OIT)."""
    out, vus = [], set()
    for r in csv.DictReader(io.StringIO(texte)):
        if r.get("sex") != "SEX_T" or r.get("classif1") not in AGES:
            continue
        p, a3 = periode(r.get("time", "")), r.get("ref_area", "")
        if not p or len(a3) != 3 or r.get("obs_value") in (None, ""):
            continue
        cle = (a3, AGES[r["classif1"]], p)
        if cle in vus:
            continue
        vus.add(cle)
        out.append({"indicateur": indicateur, "frequence": freq, "age": AGES[r["classif1"]], "pays": a3, "periode": p,
                    "valeur": round(float(r["obs_value"]), 3), "statut": r.get("obs_status", "")})
    return out


def principal() -> int:
    lignes, manques = [], []
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=300) as c:
        for ind, freq in INDICATEURS.items():
            url = BASE.format(ind)
            if not politesse.autorise(c, url):
                print(f"robots.txt refuse : {url}")
                return 2
            for essai in range(3):
                try:
                    r = c.get(url).raise_for_status()
                    lu = lire(r.text, ind, freq)
                    lignes += lu
                    print(f"{ind} : {len(lu)} lignes, {len({x['pays'] for x in lu})} pays")
                    break
                except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
                    if essai == 2:
                        manques.append(ind)
                        print(f"{ind} : abandon ({type(e).__name__})")
                    else:
                        time.sleep(20 * (essai + 1))
    if not any(x["indicateur"] == "UNE_DEAP_SEX_AGE_RT_A" for x in lignes):
        print("indicateur annuel absent : rien d'écrit")
        return 1
    lignes.sort(key=lambda x: (x["indicateur"], x["pays"], x["age"], x["periode"]))
    with SORTIE.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["indicateur", "frequence", "age", "pays", "periode", "valeur", "statut"])
        w.writeheader()
        w.writerows(lignes)
    print(f"ilostat : {len(lignes)} lignes ({CITATION})" + (f" ; manquants : {', '.join(manques)}" if manques else ""))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
