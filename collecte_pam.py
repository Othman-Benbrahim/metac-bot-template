"""Prix alimentaires de marché du Programme alimentaire mondial (PAM / WFP), publiés sur le Humanitarian Data Exchange
(jeu « global-wfp-food-prices », fichiers CSV annuels). Décision de l'auteur du 2026-12-11 (18 h 01), après la veille
EARLY-ACT KP26 (idée reprise, pas le code).

Règle de l'auteur sur la place disque : chaque fichier annuel est lu en flux dans /tmp, résumé, puis effacé. On garde
seulement des chiffres résumés : par mois, pays, denrée, unité et devise, la médiane des prix de détail (monnaie locale
et dollars) et le nombre de marchés. robots.txt vérifié avant toute requête ; jeu trouvé par l'API publique (CKAN) du HDX.
Une année déjà résumée n'est relue que si c'est l'année en cours ou la précédente (les prix arrivent avec retard).

Écrit registre/pam/annees/AAAA.csv.gz (une par année).
    python collecte_pam.py              # années manquantes + les deux dernières
    python collecte_pam.py --tout       # toutes les années
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import re
import statistics
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import httpx

import politesse

HDX = "https://data.humdata.org/api/3/action/package_show?id={id}"
JEU = "global-wfp-food-prices"
DOSSIER = Path("registre") / "pam" / "annees"
CHAMPS = ("mois", "pays", "denree", "unite", "devise", "prix_median", "usd_median", "marches")


def resumer(lignes) -> list[tuple]:
    """Prix de détail des denrées alimentaires (pas « non-food »), prix > 0 → médianes par (mois, pays, denrée, unité,
    devise). Une valeur par marché et par mois (moyenne si plusieurs relevés), puis médiane entre marchés."""
    par_marche: dict[tuple, list[tuple[float, float]]] = defaultdict(list)
    for r in lignes:
        iso = (r.get("countryiso3") or "").strip()
        if not iso or iso.startswith("#"):
            continue
        if (r.get("pricetype") or "").strip().lower() != "retail" or (r.get("category") or "").strip().lower() == "non-food":
            continue
        try:
            p = float(r.get("price") or 0)
            u = float(r.get("usdprice") or 0)
        except ValueError:
            continue
        if p <= 0:
            continue
        mois = (r.get("date") or "")[:7]
        if not re.fullmatch(r"\d{4}-\d{2}", mois):
            continue
        cle = (mois, iso, (r.get("commodity") or "").strip(), (r.get("unit") or "").strip(), (r.get("currency") or "").strip())
        par_marche[cle + ((r.get("market_id") or r.get("market") or "").strip(),)].append((p, u))
    groupes: dict[tuple, list[tuple[float, float]]] = defaultdict(list)
    for k, v in par_marche.items():
        groupes[k[:5]].append((statistics.fmean(x for x, _ in v), statistics.fmean(y for _, y in v)))
    out = []
    for k in sorted(groupes):
        v = groupes[k]
        us = [y for _, y in v if y > 0]
        out.append(k + (round(statistics.median(x for x, _ in v), 6), round(statistics.median(us), 6) if us else "", len(v)))
    return out


def ecrire(annee: int, rows: list[tuple]) -> Path:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f = DOSSIER / f"{annee}.csv.gz"
    with gzip.open(f, "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(CHAMPS)
        w.writerows(rows)
    return f


def principal(tout: bool = False) -> int:
    auj = date.today()
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=300) as c:
        url = HDX.format(id=JEU)
        if not politesse.autorise(c, url):
            print("refusé par robots.txt :", url)
            return 0
        r = c.get(url)
        r.raise_for_status()
        res = {}
        for x in r.json()["result"]["resources"]:
            m = re.search(r"wfp_food_prices_global_(\d{4})\.csv", x.get("url") or "")
            if m:
                res[int(m.group(1))] = x["url"]
        if not res:
            print("ressources introuvables ; noms :", [x.get("name") for x in r.json()["result"]["resources"]][:20])
            return 1
        print(f"années publiées : {min(res)}–{max(res)} ({len(res)})")
        for annee in sorted(res):
            f = DOSSIER / f"{annee}.csv.gz"
            if f.exists() and not tout and annee < auj.year - 1:
                continue
            u = res[annee]
            if not politesse.autorise(c, u):
                print("refusé par robots.txt :", u)
                continue
            with tempfile.NamedTemporaryFile(suffix=".csv", dir="/tmp") as tmp:   # effacé à la sortie du bloc
                with c.stream("GET", u) as s:
                    s.raise_for_status()
                    for morceau in s.iter_bytes(1 << 20):
                        tmp.write(morceau)
                tmp.flush()
                taille = Path(tmp.name).stat().st_size
                with open(tmp.name, encoding="utf-8", errors="replace", newline="") as h:
                    rows = resumer(csv.DictReader(h))
            ecrire(annee, rows)
            print(f"{annee} : {taille / 1e6:.0f} Mo lus, {len(rows)} lignes résumées, {len({x[1] for x in rows})} pays")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tout", action="store_true")
    sys.exit(principal(ap.parse_args().tout))
