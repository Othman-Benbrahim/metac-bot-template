"""Données de l'essai préenregistré juges-humeur (preenregistrements/juges-humeur.md, validé le 2026-12-11 à 8 h 56).
Tourne sur le serveur (fichier de plusieurs gigaoctets). Sorties, réécrites à chaque passage :
  - registre/juges-decisions.csv.gz (jour, juge, ville, etat, accorde) : décisions d'asile accordées (1) ou refusées
    (0), 2020-2025, jours de semaine, tirées du fichier mensuel « EOIR Case Data » (bibliothèque FOIA du ministère de la
    Justice américain). Le code du juge est l'identifiant opaque d'EOIR ; aucun nom, aucune donnée sur les demandeurs.
  - registre/juges-meteo.csv.gz (ville, etat, station, jour, tmax) : température maximale NOAA GHCN, 2010-2025.
  - registre/juges-nfl.csv (jour, equipe, resultat) : résultats des équipes de la NFL (base ouverte nflverse/nfldata).
  - registre/juges-collecte.json : comptes et vérifications (code ASYL, valeurs de décision, villes sans station).
robots.txt vérifié pour chaque site. Si le fichier EOIR ne peut pas être récupéré, rien n'est écrit pour lui.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import httpx

import politesse

REG = Path(os.environ.get("ALPHABET_REGISTRE", "registre"))
EOIR = "https://fileshare.eoir.justice.gov/EOIR%20Case%20Data%202026-1201.zip"
EOIR_SECOURS = "https://fileshare.eoir.justice.gov/EOIR%20Case%20Data.zip"   # même page FOIA, mois précédent
GHCN = "https://noaa-ghcn-pds.s3.amazonaws.com"
NFL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
DEBUT, FIN = "2020-01-01", "2025-12-31"
CLIMAT_DEBUT = "2010-01-01"
DISQUE_MIN = 20e9
csv.field_size_limit(10**9)


# ------------------------------------------------------------------ lecture des tables EOIR
def membre(z: zipfile.ZipFile, nom: str) -> str | None:
    for n in z.namelist():
        base = n.rsplit("/", 1)[-1].lower()
        if base.rsplit(".", 1)[0] == nom.lower():
            return n
    return None


def lignes(z: zipfile.ZipFile, nom: str):
    """Lignes d'une table (dictionnaires), séparateur détecté sur l'en-tête (tabulation ou virgule)."""
    m = membre(z, nom)
    if m is None:
        raise KeyError(nom)
    with z.open(m) as f:
        t = io.TextIOWrapper(f, encoding="latin-1", newline="")
        entete = t.readline()
        sep = "\t" if entete.count("\t") >= entete.count(",") else ","
        cles = [c.strip().strip('"') for c in entete.rstrip("\r\n").split(sep)]
        for r in csv.reader(t, delimiter=sep):
            if len(r) >= len(cles):
                yield {k: (v or "").strip() for k, v in zip(cles, r)}


def jour_eoir(v: str) -> str | None:
    """Dates EOIR « 2021-03-15 00:00:00.000 » ou « 03/15/2021 » → « 2021-03-15 »."""
    v = (v or "").strip()
    if len(v) >= 10 and v[4] == "-" and v[7] == "-":
        return v[:10]
    if len(v) >= 10 and v[2] == "/" and v[5] == "/":
        return f"{v[6:10]}-{v[0:2]}-{v[3:5]}"
    return None


def extraire(chemin: Path) -> tuple[list[tuple], dict]:
    from datetime import date
    info: dict = {}
    with zipfile.ZipFile(chemin) as z:
        info["tables"] = sorted(n.rsplit("/", 1)[-1] for n in z.namelist())[:80]
        asyl = [r for r in lignes(z, "tblLookUp_Appln") if (r.get("strcode") or r.get("strCode") or "").upper() == "ASYL"]
        info["asyl_description"] = [r.get("strdescription") or r.get("strDescription") for r in asyl]
        if not any("asylum" in (d or "").lower() for d in info["asyl_description"]):
            info["arret"] = "le code ASYL ne désigne pas l'asile dans tblLookUp_Appln : essai arrêté (préenregistrement)"
            return [], info
        decs, valeurs = {}, Counter()
        for r in lignes(z, "tbl_Court_Appln"):
            if r.get("APPL_CODE", "").upper() != "ASYL":
                continue
            d = r.get("APPL_DEC", "").upper()
            valeurs[d] += 1
            if d in ("G", "D") and r.get("IDNPROCEEDING"):
                decs[r["IDNPROCEEDING"]] = 1 if d == "G" else 0
        info["valeurs_appl_dec_asyl"] = dict(valeurs.most_common(12))
        villes = {r.get("BASE_CITY_CODE", ""): (r.get("BASE_CITY", ""), r.get("BASE_STATE", ""))
                  for r in lignes(z, "tblLookupBaseCity")}
        out = []
        for r in lignes(z, "b_tblProceeding"):
            p = r.get("IDNPROCEEDING")
            if p not in decs:
                continue
            j = jour_eoir(r.get("COMP_DATE", ""))
            if not j or not (DEBUT <= j <= FIN) or date.fromisoformat(j).weekday() > 4 or not r.get("IJ_CODE"):
                continue
            v, e = villes.get(r.get("BASE_CITY_CODE", ""), ("", ""))
            if v:
                out.append((j, r["IJ_CODE"], v.upper(), e.upper(), decs[p]))
        info["decisions"] = len(out)
    return out, info


# ------------------------------------------------------------------ météo
def stations(c: httpx.Client) -> tuple[list[tuple], dict]:
    st = []
    for l in c.get(f"{GHCN}/ghcnd-stations.txt").text.splitlines():
        if l.startswith("US"):
            st.append((l[0:11], l[38:40].strip(), l[41:71].strip().upper()))
    inv = defaultdict(int)
    for l in c.get(f"{GHCN}/ghcnd-inventory.txt").text.splitlines():
        if l.startswith("US") and l[31:35] == "TMAX":
            if int(l[36:40]) <= 2010 and int(l[41:45]) >= 2025:
                inv[l[0:11]] = 1
    return st, inv


def choisir_station(ville: str, etat: str, st: list[tuple], inv: dict) -> str | None:
    """Station dont le nom commence par le nom de la ville, même État, TMAX de 2010 à 2025 ; « USW » d'abord."""
    v = ville.upper().replace(".", "").strip()
    cand = [s for s in st if s[1] == etat and s[2].replace(".", "").startswith(v) and inv.get(s[0])]
    cand.sort(key=lambda s: (not s[0].startswith("USW"), s[0]))
    return cand[0][0] if cand else None


def tmax(texte: str) -> list[tuple[str, float]]:
    out = []
    for r in csv.reader(io.StringIO(texte)):
        if len(r) >= 6 and r[2] == "TMAX" and r[1].isdigit() and not r[5].strip():
            j = f"{r[1][:4]}-{r[1][4:6]}-{r[1][6:8]}"
            if CLIMAT_DEBUT <= j <= FIN:
                try:
                    out.append((j, int(r[3]) / 10))
                except ValueError:
                    pass
    return out


# ------------------------------------------------------------------ NFL
def resultats_nfl(texte: str) -> list[tuple[str, str, str]]:
    out = []
    for r in csv.DictReader(io.StringIO(texte)):
        j = r.get("gameday") or ""
        if not (DEBUT <= j <= FIN) or not r.get("home_score") or not r.get("away_score"):
            continue
        try:
            h, a = int(float(r["home_score"])), int(float(r["away_score"]))
        except ValueError:
            continue
        for eq, pour, contre in ((r["home_team"], h, a), (r["away_team"], a, h)):
            out.append((j, eq, "victoire" if pour > contre else "defaite" if pour < contre else "nul"))
    return out


def ecrire_gz(nom: str, entete: list[str], L: list) -> None:
    REG.mkdir(parents=True, exist_ok=True)
    with gzip.open(REG / nom, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(entete)
        w.writerows(L)


def principal() -> int:
    info: dict = {}
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=300, follow_redirects=True) as c:
        # 1. EOIR
        dec = []
        tmp = Path(os.environ.get("ALPHABET_CACHE", tempfile.gettempdir()))
        libre = shutil.disk_usage(tmp).free
        info["disque_libre_go"] = round(libre / 1e9, 1)
        if libre < DISQUE_MIN:
            info["eoir"] = "disque insuffisant : rien téléchargé"
        else:
            for url in (EOIR, EOIR_SECOURS):
                if not politesse.autorise(c, url):
                    info["eoir"] = "refusé par robots.txt"
                    break
                chemin = tmp / "eoir-case-data.zip"
                try:
                    with c.stream("GET", url, timeout=None) as r:
                        r.raise_for_status()
                        with open(chemin, "wb") as f:
                            for b in r.iter_bytes(1 << 20):
                                f.write(b)
                    info["eoir_url"] = url
                    info["eoir_taille_go"] = round(chemin.stat().st_size / 1e9, 2)
                    dec, i2 = extraire(chemin)
                    info.update(i2)
                    break
                except Exception as e:
                    info.setdefault("eoir_erreurs", []).append(f"{url}: {type(e).__name__}: {e}"[:300])
                finally:
                    chemin.unlink(missing_ok=True)
        if dec:
            ecrire_gz("juges-decisions.csv.gz", ["jour", "juge", "ville", "etat", "accorde"], dec)
        print(json.dumps({k: v for k, v in info.items() if k != "tables"}, ensure_ascii=False), flush=True)
        # 2. météo des villes de tribunal
        if dec and politesse.autorise(c, f"{GHCN}/ghcnd-stations.txt"):
            st, inv = stations(c)
            villes = sorted({(v, e) for _, _, v, e, _ in dec})
            M, sans = [], []
            for v, e in villes:
                s = choisir_station(v, e, st, inv)
                if not s:
                    sans.append(f"{v}, {e}")
                    continue
                try:
                    r = c.get(f"{GHCN}/csv/by_station/{s}.csv")
                    r.raise_for_status()
                    M += [(v, e, s, j, x) for j, x in tmax(r.text)]
                except Exception as ex:
                    sans.append(f"{v}, {e} ({type(ex).__name__})")
                time.sleep(1)
            info["villes_sans_station"] = sans
            if M:
                ecrire_gz("juges-meteo.csv.gz", ["ville", "etat", "station", "jour", "tmax"], M)
        # 3. NFL
        if politesse.autorise(c, NFL):
            try:
                r = c.get(NFL)
                r.raise_for_status()
                N = resultats_nfl(r.text)
                with open(REG / "juges-nfl.csv", "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["jour", "equipe", "resultat"])
                    w.writerows(N)
                info["matchs_nfl"] = len(N)
            except Exception as e:
                info["nfl"] = type(e).__name__
    (REG / "juges-collecte.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k != "tables"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
