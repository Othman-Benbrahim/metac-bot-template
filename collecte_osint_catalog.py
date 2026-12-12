"""Deux sources repérées dans osint-catalog (2026-12-12, accord de l'auteur : « prend tout ce qui a à prendre et teste ce
qui peut l'être »), sondées le même jour (robots autorisés, réponses JSON / CSV) :

1. Crowd Counting Consortium (CCC, Harvard Kennedy School / UConn, domaine public CC0) : manifestations aux États-Unis,
   trois jeux sur Harvard Dataverse (2017-2020, 2021-2024, 2025-, mis à jour chaque mois). Fichiers lus dans /tmp,
   résumés par mois puis effacés. Sortie : registre/ccc-manifestations.csv (mois, evenements, grands = taille connue
   ≥ 1 000 personnes).
2. Liste britannique des sanctions (FCDO, Open Government Licence v3) : fichier CSV officiel, une ligne par nom ; on compte
   les désignations distinctes (identifiant unique) par mois de désignation et par régime. Sortie :
   registre/sanctions-uk.csv (mois, regime, designations).
Rien n'entre dans le bot.
    uv run python collecte_osint_catalog.py [ccc] [uk]
"""
from __future__ import annotations

import csv
import gzip
import io
import re
import shutil
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

import httpx

import politesse

DATAVERSE = "https://dataverse.harvard.edu/api"
CCC_JEUX = ("doi:10.7910/DVN/6OPP7H", "doi:10.7910/DVN/9MMYDI", "doi:10.7910/DVN/RI9JFU")
UK_CSV = "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv"
SORTIE_CCC = Path("registre/ccc-manifestations.csv")
SORTIE_UK = Path("registre/sanctions-uk.csv")


def _get(c: httpx.Client, url: str, **kw) -> httpx.Response:
    if not politesse.autorise(c, url):
        raise PermissionError(f"robots.txt : {url}")
    for essai in range(4):
        r = c.get(url, **kw)
        if r.status_code in (429, 502, 503, 504):
            time.sleep(15 * (essai + 1))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()
    return r


# ------------------------------------------------------------------ CCC
def _taille(v: str) -> float | None:
    try:
        x = float(str(v).replace(",", "").strip())
        return x if x >= 0 else None
    except ValueError:
        return None


def resumer_ccc(lignes, par_mois: dict[str, list[int]]) -> None:
    """Compte par mois ; « grands » = taille connue ≥ 1 000 (size_mean, sinon size_low)."""
    for r in lignes:
        j = (r.get("date") or "").strip()
        if not re.match(r"\d{4}-\d{2}", j):
            continue
        m = par_mois.setdefault(j[:7], [0, 0])
        m[0] += 1
        t = _taille(r.get("size_mean") or "") or _taille(r.get("size_low") or "")
        if t is not None and t >= 1000:
            m[1] += 1


def _ouvrir_tableau(f: Path):
    """CSV ou TSV (même nommé .tab), .gz ou .zip (premier tableau) → itérateur de dictionnaires.
    2026-12-12 : les fichiers « .tab » du Dataverse, demandés au format d'origine, n'étaient pas séparés par des
    tabulations (0 événement au premier passage) → séparateur lu sur la ligne d'en-tête, pas sur le nom."""
    if f.suffix == ".zip":
        z = zipfile.ZipFile(f)
        nom = next(n for n in z.namelist() if n.lower().endswith((".csv", ".tab", ".tsv")))
        h = io.TextIOWrapper(z.open(nom), encoding="utf-8", errors="replace")
    elif f.suffix == ".gz":
        h = gzip.open(f, "rt", encoding="utf-8", errors="replace")
    else:
        h = open(f, encoding="utf-8", errors="replace")
    tete = h.readline()
    sep = "\t" if tete.count("\t") > tete.count(",") else ","
    return csv.DictReader(_avec_tete(tete, h), delimiter=sep)


def _avec_tete(tete: str, h):
    yield tete
    yield from h


def ccc(c: httpx.Client) -> int:
    par_mois: dict[str, list[int]] = {}
    tmp = Path(tempfile.mkdtemp(prefix="ccc-"))
    try:
        for doi in CCC_JEUX:
            fichiers = _get(c, f"{DATAVERSE}/datasets/:persistentId/versions/:latest/files",
                            params={"persistentId": doi}).json()["data"]
            donnees = [x for x in fichiers if re.search(r"\.(csv|tab|tsv|zip|gz)$", x["dataFile"].get("filename", ""), re.I)
                       and not re.search(r"dictionar|codebook|readme", x["dataFile"]["filename"], re.I)]
            if not donnees:
                print(f"CCC {doi} : aucun fichier de données ({[x['dataFile'].get('filename') for x in fichiers]})")
                continue
            x = max(donnees, key=lambda x: x["dataFile"].get("filesize", 0))
            nom = x["dataFile"]["filename"]
            f = tmp / nom
            with c.stream("GET", f"{DATAVERSE}/access/datafile/{x['dataFile']['id']}", params={"format": "original"}) as r:
                r.raise_for_status()
                with open(f, "wb") as h:
                    for morceau in r.iter_bytes():
                        h.write(morceau)
            avant = sum(v[0] for v in par_mois.values())
            tab = _ouvrir_tableau(f)
            resumer_ccc(tab, par_mois)
            if sum(v[0] for v in par_mois.values()) == avant:
                print(f"CCC {doi} : colonnes lues {list(tab.fieldnames or [])[:12]}")
            print(f"CCC {doi} : {nom}, {sum(v[0] for v in par_mois.values()) - avant} événements")
            f.unlink()
            time.sleep(2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    SORTIE_CCC.parent.mkdir(parents=True, exist_ok=True)
    with open(SORTIE_CCC, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["mois", "evenements", "grands"])
        for m in sorted(par_mois):
            w.writerow([m, *par_mois[m]])
    print(f"CCC : {len(par_mois)} mois")
    return len(par_mois)


# ------------------------------------------------------------------ sanctions britanniques
def designations_uk(texte: str) -> dict[tuple[str, str], int]:
    """CSV de la FCDO : la ligne d'en-tête est celle qui contient « Date Designated » (des lignes d'information la
    précèdent). Une désignation = un identifiant unique ; mois tiré de « Date Designated » (jj/mm/aaaa)."""
    lignes = texte.splitlines()
    i = next(k for k, l in enumerate(lignes) if "Date Designated" in l)
    vus: dict[str, tuple[str, str]] = {}
    for r in csv.DictReader(lignes[i:]):
        uid = (r.get("Unique ID") or r.get("Group ID") or "").strip()
        d = (r.get("Date Designated") or "").strip()
        reg = (r.get("Regime Name") or r.get("Regime") or "").strip() or "inconnu"
        try:
            mois = datetime.strptime(d[:10], "%d/%m/%Y").strftime("%Y-%m")
        except ValueError:
            continue
        if uid and uid not in vus:
            vus[uid] = (mois, reg)
    out: dict[tuple[str, str], int] = {}
    for mois, reg in vus.values():
        out[(mois, reg)] = out.get((mois, reg), 0) + 1
    return out


def uk(c: httpx.Client) -> int:
    D = designations_uk(_get(c, UK_CSV).content.decode("utf-8-sig", errors="replace"))
    with open(SORTIE_UK, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["mois", "regime", "designations"])
        for (m, reg), n in sorted(D.items()):
            w.writerow([m, reg, n])
    print(f"sanctions britanniques : {sum(D.values())} désignations, {len({m for m, _ in D})} mois, "
          f"{len({r for _, r in D})} régimes")
    return len(D)


def principal(quoi: list[str]) -> int:
    quoi = quoi or ["ccc", "uk"]
    echecs = 0
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=300) as c:
        for q, f in (("ccc", ccc), ("uk", uk)):
            if q not in quoi:
                continue
            try:
                if not f(c):
                    echecs += 1
            except Exception as e:
                echecs += 1
                print(f"{q} : échec {type(e).__name__} {str(e)[:200]}")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
