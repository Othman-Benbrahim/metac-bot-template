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
        if re.search(r"\.(xlsx|csv)(\?|$)|/download/\d+", h, re.I):
            u = h if h.startswith("http") else base + h
            if u not in vus:
                vus.add(u)
                out.append((t[:120], u))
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
                if r.status_code == 200 and liens(r.text):
                    page = r.text
                    break
            if page is None:
                resume["refus"] = "page des données agrégées introuvable ou sans lien"
            else:
                for titre, u in liens(page):
                    if not politesse.autorise(c, u):
                        resume["fichiers"].append({"titre": titre, "refus": "robots.txt"})
                        continue
                    r = c.get(u)
                    nom = re.sub(r"[^A-Za-z0-9._-]+", "_", (r.headers.get("content-disposition", "").split("filename=")[-1]
                                                             .strip('"; ') or u.rsplit("/", 1)[-1]))[:120] or "fichier"
                    if r.status_code != 200 or len(r.content) < 200:
                        resume["fichiers"].append({"titre": titre, "nom": nom, "refus": f"HTTP {r.status_code}"})
                        continue
                    (DOSSIER / nom).write_bytes(r.content)
                    x = {"titre": titre, "nom": nom, "octets": len(r.content)}
                    if nom.lower().endswith(".xlsx"):
                        try:
                            x["entete"] = colonnes_xlsx(DOSSIER / nom, 2)
                        except Exception as e:
                            x["entete"] = f"illisible ({type(e).__name__})"
                    resume["fichiers"].append(x)
    (DOSSIER / "resume.json").write_text(json.dumps(resume, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resume, ensure_ascii=False, indent=1))
    return 0 if not resume["refus"] else 1


if __name__ == "__main__":
    sys.exit(principal())
