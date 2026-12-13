"""ACLED, données agrégées (compte « Open » de l'auteur), 2026-12-13.

Accord de l'auteur (9 h 36 « branche tout ce que tu peux » ; 9 h 48 « on ne peut pas le faire directement ? ») ; compte
myACLED gratuit, secrets ACLED_EMAIL et ACLED_PASSWORD (jamais écrits ni affichés).

Le serveur se connecte avec le compte de l'auteur (connexion documentée par ACLED : POST /user/login?_format=json), lit
la page « Aggregated data », télécharge les fichiers agrégés (régions par semaine et province ; violence politique par
pays-mois), en respectant robots.txt. Les conditions d'ACLED limitent la republication : TOUT reste sur le serveur
(~/donnees/acled), rien dans les dépôts publics ; seuls nos résultats (hypothèses, couleurs) seront publiés.
    python collecte_acled.py            # connexion, liens, téléchargement, résumé (premier passage : sonde)
"""
from __future__ import annotations

import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx

import politesse

DOSSIER = Path.home() / "donnees" / "acled"
BASE = "https://acleddata.com"
PAGES = (f"{BASE}/conflict-data/download-data-files/aggregated-data",
         f"{BASE}/conflict-data/data-export-tool/aggregated-data",
         f"{BASE}/aggregated-data")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def connecter(c: httpx.Client) -> str | None:
    """Connexion par jeton OAuth (voie documentée par ACLED pour les scripts : POST /oauth/token) ; la connexion du
    site (/user/login) est interdite aux robots par robots.txt (2026-12-13), on ne la tente jamais. Rend la raison
    d'un échec, ou None si le jeton est posé sur le client."""
    e, p = os.environ.get("ACLED_EMAIL", "").strip(), os.environ.get("ACLED_PASSWORD", "")
    if not e or not p:
        return "ACLED_EMAIL ou ACLED_PASSWORD absent"
    u = f"{BASE}/oauth/token"
    if not politesse.autorise(c, u):
        return "robots.txt interdit aussi /oauth/token"
    r = c.post(u, data={"username": e, "password": p, "grant_type": "password", "client_id": "acled",
                        "scope": "authenticated"})
    print(f"jeton : HTTP {r.status_code}")                     # jamais le corps (il contient le jeton)
    if r.status_code != 200:
        return f"jeton refusé (HTTP {r.status_code})"
    try:
        jeton = r.json()["access_token"]
    except Exception:
        return "réponse sans jeton"
    c.headers["Authorization"] = f"Bearer {jeton}"
    return None


def liens(html: str, base: str = BASE) -> list[tuple[str, str]]:
    """(libellé, adresse) des fichiers à télécharger : .xlsx / .csv / /download/…"""
    out, vus = [], set()
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        h, t = m.group(1), re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()
        if re.search(r"\.(xlsx|xls|csv|zip)(\?|$)|/download/\d+|/system/files/|/sites/default/files/", h, re.I):
            u = h if h.startswith("http") else base + h
            if u not in vus:
                vus.add(u)
                out.append((t[:120], u))
    return out


def sous_pages(html: str, base: str = BASE) -> list[str]:
    """Pages des fichiers agrégés (« /aggregated/… »), dans l'ordre de la page."""
    out = []
    for h in re.findall(r'href="((?:https://acleddata\.com)?/aggregated/[^"#?]+)"', html):
        u = h if h.startswith("http") else base + h
        if u not in out:
            out.append(u)
    return out


def colonnes_xlsx(f: Path, n: int = 3) -> list[list[str]]:
    """Premières lignes de la première feuille d'un .xlsx (sans dépendance), pour connaître la forme du fichier."""
    with zipfile.ZipFile(f) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                partages.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        feuille = sorted(x for x in z.namelist() if x.startswith("xl/worksheets/sheet"))[0]
        lignes = []
        for row in ET.fromstring(z.read(feuille)).iter(f"{{{NS['m']}}}row"):
            vals = []
            for cel in row.findall("m:c", NS):
                v = cel.find("m:v", NS)
                x = v.text if v is not None else ""
                if cel.get("t") == "s" and x:
                    x = partages[int(x)]
                vals.append(x)
            lignes.append(vals)
            if len(lignes) >= n:
                break
        return lignes


def lignes_xlsx(f: Path):
    """Toutes les lignes de la première feuille d'un .xlsx, en flux (fichiers de plusieurs Mo, sans dépendance)."""
    with zipfile.ZipFile(f) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as h:
                for _, el in ET.iterparse(h):
                    if el.tag == f"{{{NS['m']}}}si":
                        partages.append("".join(t.text or "" for t in el.iter(f"{{{NS['m']}}}t")))
                        el.clear()
        feuille = sorted(x for x in z.namelist() if x.startswith("xl/worksheets/sheet"))[0]
        with z.open(feuille) as h:
            for _, el in ET.iterparse(h):
                if el.tag != f"{{{NS['m']}}}row":
                    continue
                vals = []
                for cel in el.findall("m:c", NS):
                    v = cel.find("m:v", NS)
                    x = v.text if v is not None else ""
                    if cel.get("t") == "s" and x:
                        x = partages[int(x)]
                    elif cel.get("t") == "inlineStr":
                        x = "".join(t.text or "" for t in cel.iter(f"{{{NS['m']}}}t"))
                    vals.append(x)
                el.clear()
                yield vals


def jour_semaine(x: str) -> str | None:
    """Date de la semaine : nombre de série Excel (42406) ou date ISO."""
    from datetime import date, timedelta
    x = (x or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", x):
        return x[:10]
    try:
        return (date(1899, 12, 30) + timedelta(days=int(float(x)))).isoformat()
    except ValueError:
        return None


def derniers_fichiers(dossier: Path = DOSSIER) -> list[Path]:
    """Le fichier le plus récent de chaque région (date « up_to_week_of-AAAA-MM-JJ » du nom) : sans cela, les semaines
    communes à deux téléchargements successifs seraient comptées deux fois (relecture du 13/12)."""
    par_region: dict[str, tuple[str, Path]] = {}
    for f in dossier.glob("*aggregated_data*.xlsx"):
        m = re.search(r"^(.*?)_aggregated_data.*?(\d{4}-\d{2}-\d{2})", f.name)
        region, d = (m.group(1), m.group(2)) if m else (f.name, "")
        if region not in par_region or d > par_region[region][0]:
            par_region[region] = (d, f)
    return sorted(f for _, f in par_region.values())


def series(dossier: Path = DOSSIER) -> dict:
    """Fichiers régionaux (semaine × province) → séries par pays et semaine : événements de violence politique,
    manifestations, morts. Écrit dossier/series.csv (serveur seulement)."""
    import csv
    S: dict[tuple[str, str], list[float]] = {}
    region_de: dict[str, str] = {}   # 2026-12-13 : région (nom du fichier) de chaque pays, pour repérer un fichier en retard
    for f in derniers_fichiers(dossier):
        m = re.search(r"^(.*?)_aggregated_data", f.name)
        region = m.group(1) if m else f.stem
        tete = None
        for l in lignes_xlsx(f):
            if tete is None:
                tete = [x.strip().upper() for x in l]
                continue
            r = dict(zip(tete, l))
            j, pays = jour_semaine(r.get("WEEK", "")), (r.get("COUNTRY") or "").strip()
            if not j or not pays:
                continue
            try:
                ev, mo = float(r.get("EVENTS") or 0), float(r.get("FATALITIES") or 0)
            except ValueError:
                continue
            d = (r.get("DISORDER_TYPE") or "").lower()
            region_de[pays] = region
            x = S.setdefault((pays, j), [0.0, 0.0, 0.0])
            if "political violence" in d:
                x[0] += ev
            if "demonstration" in d:
                x[1] += ev
            x[2] += mo
    with (dossier / "series.csv").open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["pays", "semaine", "violence", "manifestations", "morts", "region"])
        for (p, j), v in sorted(S.items()):
            w.writerow([p, j] + [round(a, 3) for a in v] + [region_de.get(p, "")])
    return {"pays": len({p for p, _ in S}), "lignes": len(S),
            "debut": min((j for _, j in S), default=None), "fin": max((j for _, j in S), default=None)}


def principal() -> int:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    resume = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "fichiers": [], "refus": None}
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=180) as c:
        raison = connecter(c)
        if raison:
            resume["refus"] = raison
        else:
            page = None
            for u in PAGES:
                if not politesse.autorise(c, u):
                    continue
                r = c.get(u)
                print(f"page {u} : HTTP {r.status_code}")
                if r.status_code == 200 and (sous_pages(r.text) or liens(r.text)):
                    page = r.text
                    break
            if page is None:
                resume["refus"] = "page des données agrégées introuvable ou sans lien"
            else:
                a_prendre = list(liens(page))
                for sp in sous_pages(page)[:20]:                     # une page par fichier, réservée aux comptes
                    if not politesse.autorise(c, sp):
                        resume["fichiers"].append({"titre": sp, "refus": "robots.txt"})
                        continue
                    r = c.get(sp)
                    L = liens(r.text) if r.status_code == 200 else []
                    print(f"sous-page {sp.rsplit('/', 1)[-1]} : HTTP {r.status_code}, {len(L)} lien(s)")
                    if not L:
                        resume["fichiers"].append({"titre": sp, "refus": f"aucun fichier (HTTP {r.status_code})"})
                    a_prendre += [(sp.rsplit("/", 1)[-1] + " · " + t_, u_) for t_, u_ in L]
                vus = set()
                for titre, u in a_prendre:
                    if u in vus:
                        continue
                    vus.add(u)
                    if not politesse.autorise(c, u):
                        resume["fichiers"].append({"titre": titre, "refus": "robots.txt"})
                        continue
                    r = c.get(u)
                    nom = re.sub(r"[^A-Za-z0-9._-]+", "_", (r.headers.get("content-disposition", "").split("filename=")[-1]
                                                             .strip('"; ') or u.split("?")[0].rsplit("/", 1)[-1]))[:120] or "fichier"
                    if r.status_code != 200 or len(r.content) < 200 or "text/html" in r.headers.get("content-type", ""):
                        resume["fichiers"].append({"titre": titre, "nom": nom, "refus": f"HTTP {r.status_code} "
                                                   f"{r.headers.get('content-type', '')[:30]}"})
                        continue
                    (DOSSIER / nom).write_bytes(r.content)
                    x = {"titre": titre, "nom": nom, "octets": len(r.content)}
                    if nom.lower().endswith(".xlsx"):
                        try:
                            x["entete"] = colonnes_xlsx(DOSSIER / nom, 1)   # en-tête seul : aucune ligne de données dans le journal
                        except Exception as e:
                            x["entete"] = f"illisible ({type(e).__name__})"
                    resume["fichiers"].append(x)
                if not any("octets" in x for x in resume["fichiers"]):
                    resume["refus"] = "aucun fichier téléchargé"
    if any("octets" in x for x in resume["fichiers"]) or list(DOSSIER.glob("*aggregated_data*.xlsx")):
        try:
            resume["series"] = series()
        except Exception as e:
            resume["series"] = f"échec {type(e).__name__}: {str(e)[:150]}"
    (DOSSIER / "resume.json").write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resume, ensure_ascii=False, indent=1))
    return 0 if not resume["refus"] else 1


if __name__ == "__main__":
    sys.exit(principal())
