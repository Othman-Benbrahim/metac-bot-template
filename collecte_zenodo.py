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
API = "https://zenodo.org/api/records/{id}"
PAUSE = 10                              # exception documentée (politesse.API_OFFICIELLES) : requêtes espacées

JEUX = {
    # Actions occidentales contre la flotte fantôme russe (I. Bischoff, Discuss Data ; ODC-By 1.0) : arraisonnements,
    # détentions, saisies, procès, amendes ; 26/12/2024 → 14/06/2026.
    "21068580": {"nom": "flotte fantôme (actions occidentales, Bischoff)", "licence": "ODC-By 1.0",
                 "garder": (".xlsx",), "inspecter": ()},
    # Contrôles d'internet en Asie centrale, 2020-2026 (Univ. d'État de Termez) : données OONI agrégées par mois.
    # Données dérivées d'OONI : CC BY-NC-SA 4.0 (usage non commercial) ; code : CC BY 4.0.
    "24097295": {"nom": "contrôles d'internet en Asie centrale (OONI, 2020-2026)", "licence": "CC BY-NC-SA 4.0 (données)",
                 "garder": ("README.md", "processed_data_part3.zip"),
                 "inspecter": ("processed_data_part1.zip", "processed_data_part2.zip", "code_and_results.zip")},
}
TAILLE_MAX_GARDEE = 2_000_000          # au-delà, le fichier est seulement inspecté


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
            print(f"Zenodo {num} — {jeu['nom']} : version {version}, publié {meta.get('created', '')[:10]}"
                  + (f", dernière version : {recent}" if recent else ""))
            for f in meta.get("files") or []:
                nom = f.get("key") or ""
                lien = (f.get("links") or {}).get("self") or ""
                taille = int(f.get("size") or 0)
                garder, inspecter = _retenu(nom, jeu["garder"]), _retenu(nom, jeu["inspecter"])
                if not (garder or inspecter) or not lien:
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
                if garder and len(contenu) <= TAILLE_MAX_GARDEE:
                    dest = REG / num / nom
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(contenu)
                    etat.setdefault(num, {"nom": jeu["nom"], "licence": jeu["licence"], "fichiers": {}})
                    etat[num].update(version=version, verifie=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
                    etat[num]["fichiers"][nom] = {"taille": len(contenu), "sha256": hashlib.sha256(contenu).hexdigest()}
                    print(f"  gardé : {dest} ({len(contenu) // 1000} ko)")
    REG.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(principal())
