"""Jeux de données déposés sur Zenodo, téléchargés tels quels dans le registre (2026-12-03, veille du soir, décision de
l'auteur : « on exploite ces trois là »).

Chaque jeu : numéro de dépôt Zenodo, fichiers à garder (petits), fichiers seulement à INSPECTER (archives trop lourdes
pour le dépôt : on affiche leur contenu dans le journal, sans les enregistrer), licence notée. Rien n'entre dans le bot.
API de Zenodo : exception documentée dans politesse.py (décision de l'auteur, 2026-12-03) ; une requête toutes les 10 secondes.

Registre : registre/zenodo/<numéro>/<fichier> et registre/zenodo/etat.json (date, taille et empreinte SHA-256 de chaque
fichier gardé, version du dépôt).

    python collecte_zenodo.py
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import httpx

import politesse

REG = Path("registre") / "zenodo"
ETAT = REG / "etat.json"
API = "https://zenodo.org/api/records/{id}/versions/latest"   # toujours la dernière version du dépôt
PAUSE = 10                              # exception documentée (politesse.API_OFFICIELLES) : requêtes espacées

JEUX = {
    # Actions occidentales contre la flotte fantôme russe (I. Bischoff, Discuss Data ; ODC-By 1.0) : arraisonnements,
    # détentions, saisies, procès, amendes ; 26/12/2024 → 14/06/2026.
    "21068580": {"nom": "flotte fantôme (actions occidentales, Bischoff)", "licence": "ODC-By 1.0",
                 "garder": (".xlsx",), "inspecter": (), "extraire": {}},
    # Arraisonnements et détentions en mer par des États européens et les opérations navales de l'UE (IRINI, Atalanta),
    # déc. 2024 → 3 déc. 2026 : 25 cas, base légale invoquée, réponse de l'État du pavillon, statut de sanction
    # (veille du 3 déc., veille/semaine-2026-12-03.md). Licence lue dans les métadonnées au premier passage.
    "24800401": {"nom": "flotte fantôme (arraisonnements et détentions en Europe, relevé juridique)", "licence": "voir métadonnées",
                 "garder": (".csv", ".xlsx", ".json", ".md", ".txt"), "inspecter": (".zip",), "extraire": {}},
    # Contrôles d'internet en Asie centrale, 2020-2026 (Univ. d'État de Termez) : données OONI agrégées par mois.
    # Données dérivées d'OONI : CC BY-NC-SA 4.0 (usage non commercial) ; code : CC BY 4.0.
    "24097295": {"nom": "contrôles d'internet en Asie centrale (OONI, 2020-2026)", "licence": "CC BY-NC-SA 4.0 (données)",
                 "garder": ("README.md",), "inspecter": (),
                 # le tableau pays-mois des auteurs (part mensuelle de domaines bloqués), seul fichier utile à la carte
                 "extraire": {"code_and_results.zip": ("05_Tahlil/blocking_country_month.csv",
                                                       "05_Tahlil/S1_sensitivity_monthly.csv")}},
}
TAILLE_MAX_GARDEE = 2_000_000          # au-delà, le fichier est seulement inspecté


def xlsx_vers_csv(contenu: bytes) -> str:
    """Première feuille d'un classeur Excel → CSV, sans dépendance (zip + XML) ; cellules vides gardées."""
    import csv
    import re
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(contenu)) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                partages.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
        feuille = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]
        lignes = []
        for row in ET.fromstring(z.read(feuille)).iter(f"{{{ns['m']}}}row"):
            vals = {}
            for c in row.findall("m:c", ns):
                col = re.match(r"[A-Z]+", c.get("r", "A")).group(0)
                idx = 0
                for ch in col:
                    idx = idx * 26 + ord(ch) - 64
                v = c.find("m:v", ns)
                t = c.get("t")
                if t == "s" and v is not None:
                    val = partages[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(f"{{{ns['m']}}}t"))
                else:
                    val = v.text if v is not None else ""
                vals[idx - 1] = (val or "").strip()
            if vals:
                lignes.append([vals.get(i, "") for i in range(max(vals) + 1)])
    sortie = io.StringIO()
    csv.writer(sortie).writerows(lignes)
    return sortie.getvalue()


def _retenu(nom: str, motifs: tuple[str, ...]) -> bool:
    return any(nom == m or nom.endswith(m) for m in motifs)


def principal() -> int:
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}
    erreurs = 0
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=120, follow_redirects=True) as c:
        for num, jeu in JEUX.items():
            url = API.format(id=num)
            if not politesse.autorise(c, url):
                print(f"::warning::Zenodo {num} : robots.txt refuse {url} ; rien collecté.")
                continue
            try:
                meta = c.get(url).raise_for_status().json()
            except Exception as e:
                print(f"::warning::Zenodo {num} : métadonnées illisibles ({type(e).__name__}: {str(e)[:120]})")
                erreurs += 1
                continue
            time.sleep(PAUSE)
            version = (meta.get("metadata") or {}).get("version") or meta.get("revision")
            recent = (meta.get("links") or {}).get("latest")
            lic = ((meta.get("metadata") or {}).get("license") or {}).get("id") or "?"
            if jeu["licence"] == "voir métadonnées":
                jeu = {**jeu, "licence": lic}
            print(f"Zenodo {num} — {jeu['nom']} : licence {lic}, version {version}, publié {meta.get('created', '')[:10]}"
                  + (f", dernière version : {recent}" if recent else ""))
            for f in meta.get("files") or []:
                nom = f.get("key") or ""
                lien = (f.get("links") or {}).get("self") or ""
                taille = int(f.get("size") or 0)
                garder, inspecter = _retenu(nom, jeu["garder"]), _retenu(nom, jeu["inspecter"])
                extraire = jeu.get("extraire", {}).get(nom, ())
                if not (garder or inspecter or extraire) or not lien:
                    continue
                if not politesse.autorise(c, lien):
                    print(f"::warning::{nom} : robots.txt refuse le téléchargement ; non forcé.")
                    continue
                try:
                    contenu = c.get(lien).raise_for_status().content
                except Exception as e:
                    print(f"::warning::{nom} : téléchargement impossible ({type(e).__name__})")
                    erreurs += 1
                    continue
                time.sleep(PAUSE)
                if nom.endswith(".zip"):
                    with zipfile.ZipFile(io.BytesIO(contenu)) as z:
                        noms = z.namelist()
                        print(f"  {nom} ({taille / 1e6:.1f} Mo) : {len(noms)} fichiers ; "
                              + ", ".join(f"{n} ({z.getinfo(n).file_size // 1000} ko)" for n in noms[:40]))
                etat.setdefault(num, {"nom": jeu["nom"], "licence": jeu["licence"], "fichiers": {}})
                etat[num].update(version=version, depot=meta.get("id"),
                                 verifie=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
                if extraire:
                    with zipfile.ZipFile(io.BytesIO(contenu)) as z:
                        for membre in extraire:
                            if membre not in z.namelist():
                                print(f"::warning::{nom} : {membre} absent de l'archive")
                                continue
                            octets = z.read(membre)
                            dest = REG / num / Path(membre).name
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            dest.write_bytes(octets)
                            etat[num]["fichiers"][f"{nom}/{membre}"] = {"taille": len(octets),
                                                                       "sha256": hashlib.sha256(octets).hexdigest()}
                            print(f"  extrait : {dest} ({len(octets) // 1000} ko)")
                if garder and nom.endswith(".xlsx"):
                    dest = REG / num / (Path(nom).stem + ".csv")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_text(xlsx_vers_csv(contenu), encoding="utf-8")
                    print(f"  converti : {dest}")
                if garder and len(contenu) <= TAILLE_MAX_GARDEE:
                    dest = REG / num / nom
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(contenu)
                    etat[num]["fichiers"][nom] = {"taille": len(contenu), "sha256": hashlib.sha256(contenu).hexdigest()}
                    print(f"  gardé : {dest} ({len(contenu) // 1000} ko)")
    REG.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    erreurs += collecte_osf()
    return 1 if erreurs else 0


# 2026-12-04 (décision de l'auteur) : projets de l'Open Science Framework, même principe (petits fichiers gardés tels
# quels, liste complète affichée). kys8z : Uscinski et al., « Have beliefs in conspiracy theories increased over
# time? », PLOS ONE 2022 (sondages répétés 1966-2021) ; repère de fond du compartiment humain:croyance_complot.
# Le robots.txt de l'OSF refuse son API aux robots ; l'auteur a téléchargé kys8z à la main le 2026-12-04
# (registre/osf-kys8z). Aucun projet OSF n'est donc collecté automatiquement ; la fonction reste pour un futur accord.
OSF: dict[str, str] = {}
OSF_API = "https://api.osf.io/v2/nodes/{id}/files/osfstorage/"
OSF_TYPES = (".csv", ".xlsx", ".xls", ".dta", ".sav", ".rds", ".rdata", ".txt", ".md", ".pdf", ".docx")


def collecte_osf() -> int:
    erreurs = 0
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=120, follow_redirects=True) as c:
        for num, nom in OSF.items():
            a_voir, vus = [OSF_API.format(id=num)], 0
            while a_voir and vus < 60:
                url = a_voir.pop(0)
                if not politesse.autorise(c, url):
                    print(f"::warning::OSF {num} : robots.txt refuse {url} ; non forcé.")
                    break
                try:
                    js = c.get(url).raise_for_status().json()
                except Exception as e:
                    print(f"::warning::OSF {num} : liste illisible ({type(e).__name__})")
                    erreurs += 1
                    break
                time.sleep(PAUSE)
                for f in js.get("data", []):
                    a = f.get("attributes", {})
                    vus += 1
                    if a.get("kind") == "folder":
                        lien = ((f.get("relationships") or {}).get("files") or {}).get("links", {}).get("related", {})
                        if isinstance(lien, dict) and lien.get("href"):
                            a_voir.append(lien["href"])
                        continue
                    chemin, taille = a.get("materialized_path") or a.get("name") or "", int(a.get("size") or 0)
                    print(f"  OSF {num} : {chemin} ({taille // 1000} ko)")
                    telecharger = (f.get("links") or {}).get("download")
                    if (not telecharger or taille > TAILLE_MAX_GARDEE
                            or not chemin.lower().endswith(OSF_TYPES) or chemin.lower().endswith(".pdf")):
                        continue
                    try:
                        contenu = c.get(telecharger).raise_for_status().content
                    except Exception as e:
                        print(f"::warning::OSF {num} {chemin} : téléchargement impossible ({type(e).__name__})")
                        erreurs += 1
                        continue
                    time.sleep(PAUSE)
                    dest = REG / f"osf-{num}" / chemin.strip("/")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(contenu)
                    etat.setdefault(f"osf-{num}", {"nom": nom, "licence": "voir le projet OSF", "fichiers": {}})
                    etat[f"osf-{num}"]["fichiers"][chemin] = {"taille": len(contenu),
                                                             "sha256": hashlib.sha256(contenu).hexdigest()}
                    etat[f"osf-{num}"]["verifie"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
                    print(f"  gardé : {dest}")
                    if chemin.lower().endswith(".xlsx"):
                        dest.with_suffix(".csv").write_text(xlsx_vers_csv(contenu), encoding="utf-8")
                nxt = (js.get("links") or {}).get("next")
                if nxt:
                    a_voir.append(nxt)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return erreurs


if __name__ == "__main__":
    sys.exit(principal())
