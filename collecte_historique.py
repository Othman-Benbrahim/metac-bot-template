"""Reconstitution de l'historique de nos séries courtes (accord de l'auteur du 2026-12-11, 20 h 07) : beaucoup de
compartiments restaient gris dans les hypothèses d'actualité parce que NOTRE collecte est récente, alors que les sources
ont des archives longues. Même mesure, même source, rien de remplacé : on remplit le passé.

  ooni : API d'agrégation d'OONI (comme collecte_ooni.py), depuis 2016, pour les pays cités par la carte (« ooni:XX »),
         une requête par pays, par test et par année → registre/ooni-historique.csv (même format que ooni-censure.csv).
  feux : fichiers annuels par pays de FIRMS (VIIRS S-NPP, archive standard, 2012 à l'an dernier ; robots.txt vérifié),
         pour les pays cités par la carte (« feux:XX ») ; chaque fichier est lu dans /tmp, compté par jour puis effacé
         → registre/feux-historique.csv (pays, jour, detections, forte_confiance ; jours sans détection à 0).
         Différence connue : FIRMS rattache les points aux pays par ses propres frontières (notre collecte du jour, par
         celles de Natural Earth) ; écart possible sur les zones frontalières.
Une case déjà lue (pays × année, ou pays × test × année) n'est pas relue (registre/historique-cases.json), sauf
l'année en cours pour OONI. Les adaptateurs ooni et feux complètent nos séries du jour par ces fichiers ; nos relevés
du jour l'emportent en cas de doublon.

    python collecte_historique.py ooni
    python collecte_historique.py feux
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tempfile
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import httpx

import politesse

CASES = Path("registre") / "historique-cases.json"
OONI_H = Path("registre") / "ooni-historique.csv"
FEUX_H = Path("registre") / "feux-historique.csv"
OONI_DEBUT, FEUX_DEBUT = 2016, 2012
FIRMS = "https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/{an}/viirs-snpp_{an}_{nom}.csv"
# noms des fichiers de FIRMS : plusieurs essais par pays (le premier qui répond est gardé dans les cases)
NOMS_FIRMS = {"US": ["United_States"], "UA": ["Ukraine"], "LB": ["Lebanon"], "ZM": ["Zambia"],
              "SY": ["Syria", "Syrian_Arab_Republic"], "RU": ["Russia", "Russian_Federation"], "CN": ["China"],
              "BR": ["Brazil"], "IR": ["Iran", "Iran_(Islamic_Republic_of)"], "IL": ["Israel"], "IN": ["India"],
              "AU": ["Australia"], "CA": ["Canada"], "ID": ["Indonesia"], "SD": ["Sudan"], "IQ": ["Iraq"]}


def pays_carte(prefixe: str) -> list[str]:
    vus = set()
    for f in sorted(Path("ecosystemes").rglob("*.yaml")):
        vus |= set(re.findall(rf"\b{prefixe}:([A-Z]{{2}})\b", f.read_text(encoding="utf-8")))
    return sorted(vus)


def lire_cases() -> dict:
    try:
        return json.loads(CASES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ecrire_csv(f: Path, champs: list[str], lignes: dict[tuple, list]) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(champs)
        for k in sorted(lignes, key=lambda k: (k[1], k[0]) + tuple(k[2:])):
            w.writerow(list(k) + list(lignes[k]))


def lire_csv(f: Path, n_cle: int) -> dict[tuple, list]:
    if not f.exists():
        return {}
    with f.open(encoding="utf-8") as h:
        r = csv.reader(h)
        next(r, None)
        return {tuple(x[:n_cle]): x[n_cle:] for x in r if x}


# ------------------------------------------------------------------ OONI
def ooni(auj: date) -> int:
    import collecte_ooni as co
    cases = lire_cases()
    L = lire_csv(OONI_H, 3)
    pays = pays_carte("ooni")
    print(f"OONI : {len(pays)} pays de la carte : {', '.join(pays)}")
    n = 0
    with httpx.Client(headers=co.UA, follow_redirects=True, timeout=180) as c:
        for p in pays:
            for an in range(OONI_DEBUT, auj.year + 1):
                for t in co.TESTS:
                    k = f"ooni:{p}:{t}:{an}"
                    if cases.get(k) and an < auj.year:
                        continue
                    fin = min(date(an, 12, 31), auj - timedelta(days=1))
                    corps = co.obtenir(c, {"probe_cc": p, "test_name": t, "since": f"{an}-01-01",
                                           "until": (fin + timedelta(days=1)).isoformat(), "axis_x": "measurement_start_day"})
                    time.sleep(0.3)
                    if corps is None:
                        continue
                    for j, m, a, cf in co.lignes_api(corps):
                        if m and j[:4] == str(an):
                            L[(p, j, t)] = [m, a, cf]
                    cases[k] = auj.isoformat()
                    n += 1
            ecrire_csv(OONI_H, ["pays", "jour", "test", "mesures", "anomalies", "confirmees"], L)
            CASES.write_text(json.dumps(cases, ensure_ascii=False, indent=0), encoding="utf-8")
            print(f"  {p} : {sum(1 for k in L if k[0] == p)} jours × tests")
    print(f"OONI : {n} requêtes, {len(L)} lignes dans {OONI_H}")
    return 0


# ------------------------------------------------------------------ FIRMS
def compter_firms(chemin: str) -> tuple[Counter, Counter]:
    det, forte = Counter(), Counter()
    with open(chemin, encoding="utf-8", errors="replace", newline="") as h:
        for r in csv.DictReader(h):
            j = (r.get("acq_date") or "")[:10]
            if len(j) == 10:
                det[j] += 1
                if (r.get("confidence") or "").strip().lower() in ("h", "high"):
                    forte[j] += 1
    return det, forte


def feux(auj: date) -> int:
    cases = lire_cases()
    L = lire_csv(FEUX_H, 2)
    pays = pays_carte("feux")
    print(f"FIRMS : {len(pays)} pays de la carte : {', '.join(pays)}")
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=600) as c:
        for p in pays:
            noms = NOMS_FIRMS.get(p)
            if not noms:
                print(f"  {p} : nom de fichier FIRMS inconnu, ignoré")
                continue
            for an in range(FEUX_DEBUT, auj.year):
                k = f"feux:{p}:{an}"
                if cases.get(k):
                    continue
                for nom in ([cases[f"feux:{p}:nom"]] if cases.get(f"feux:{p}:nom") else noms):
                    url = FIRMS.format(an=an, nom=nom)
                    if not politesse.autorise(c, url):
                        print("  refusé par robots.txt :", url)
                        break
                    with tempfile.NamedTemporaryFile(suffix=".csv", dir="/tmp") as tmp:   # effacé à la sortie
                        with c.stream("GET", url) as s:
                            if s.status_code == 404:
                                continue
                            s.raise_for_status()
                            for morceau in s.iter_bytes(1 << 20):
                                tmp.write(morceau)
                        tmp.flush()
                        det, forte = compter_firms(tmp.name)
                    j = date(an, 1, 1)
                    while j.year == an:
                        L[(p, j.isoformat())] = [det.get(j.isoformat(), 0), forte.get(j.isoformat(), 0)]
                        j += timedelta(days=1)
                    cases[k], cases[f"feux:{p}:nom"] = auj.isoformat(), nom
                    print(f"  {p} {an} : {sum(det.values())} détections")
                    break
                else:
                    print(f"  {p} {an} : aucun fichier ({', '.join(noms)})")
                time.sleep(1)
            ecrire_csv(FEUX_H, ["pays", "jour", "detections", "forte_confiance"], L)
            CASES.write_text(json.dumps(cases, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"FIRMS : {len(L)} lignes dans {FEUX_H}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("quoi", choices=["ooni", "feux"])
    a = ap.parse_args()
    sys.exit((ooni if a.quoi == "ooni" else feux)(date.today()))
