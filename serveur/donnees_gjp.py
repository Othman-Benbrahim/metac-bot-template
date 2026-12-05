"""Téléchargement des révisions du Good Judgment Project (Kabra 2026) sur le serveur Oracle (2026-12-05).

Décision de l'auteur du 2026-12-05, 7 h 30 (« oui ») : télécharger les fichiers utiles de « Half a Million Second
Thoughts: Forecast Revisions in the Good Judgment Project » (Aman Kabra, Zenodo 10.5281/zenodo.24846477, v1.1.0 ;
données CC0 1.0, code MIT ; dérivé de GJP Data v1.0, 10.7910/DVN/BPCDH5) pour l'étude du temps qui passe
(preenregistrements/gjp-temps-qui-passe.md, écrit APRÈS avoir vu les noms de colonnes, AVANT tout calcul).

- Fichiers : ~/alphabet/donnees-externes/gjp-revisions/ (hors dépôt git, trop gros ; compris dans les sauvegardes du
  disque Oracle). Seuls les fichiers absents ou abîmés sont téléchargés ; chaque fichier est vérifié par son empreinte
  SHA-256 (SHA256SUMS.txt du dépôt Zenodo).
- Documentation (CC0, petite) copiée dans donnees/gjp-revisions/ : README.md, data_dictionary.csv, LICENSE.md,
  CITATION.cff.
- registre/gjp-schema.json : pour chaque fichier Parquet, colonnes, types et nombre de lignes (aucune donnée).
    uv run python serveur/donnees_gjp.py
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

BASE = "https://zenodo.org/records/24846477/files/{nom}?download=1"
DOSSIER = Path.home() / "alphabet" / "donnees-externes" / "gjp-revisions"
DOC = Path("donnees") / "gjp-revisions"
SCHEMA = Path("registre") / "gjp-schema.json"
ANS = ("y1", "y2", "y3", "y4")
FICHIERS = (["SHA256SUMS.txt", "README.md", "data_dictionary.csv", "LICENSE.md", "CITATION.cff", "questions.parquet",
             "conditions.parquet", "continued_histories.parquet"]
            + [f"{t}_{a}.parquet" for t in ("forecast_spans", "crowd_days", "prior_performance", "dynamic_quality",
                                            "person_question_scores") for a in ANS])
COPIES = ("README.md", "data_dictionary.csv", "LICENSE.md", "CITATION.cff")
UA = "alphabet-situationnel/1.0 (non-commercial research; CC0 data)"   # en-tête HTTP : ASCII seulement


def empreinte(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def lire_sommes(texte: str) -> dict[str, str]:
    out = {}
    for l in texte.splitlines():
        parts = l.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            out[parts[-1].lstrip("*").split("/")[-1]] = parts[0].lower()
    return out


def telecharger(c: httpx.Client, nom: str, dest: Path) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    with c.stream("GET", BASE.format(nom=nom)) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for bloc in r.iter_bytes(1 << 20):
                f.write(bloc)
    tmp.replace(dest)


def ecrire_erreur(raison: str) -> None:
    SCHEMA.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA.write_text(json.dumps({"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                                  "erreurs": [raison], "fichiers": {}}, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")


def complet() -> bool:
    """Tous les fichiers déjà là, vérifiés lors d'un passage précédent sans erreur : rien à refaire."""
    try:
        d = json.loads(SCHEMA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (not d.get("erreurs") and d.get("fichiers")
            and all((DOSSIER / n).exists() for n in FICHIERS if n.endswith(".parquet")))


def principal() -> int:
    if complet():
        print("GJP : fichiers déjà en place et vérifiés ; rien à faire")
        return 0
    DOSSIER.mkdir(parents=True, exist_ok=True)
    try:
        return telecharger_tout()
    except Exception as e:                       # toujours une trace dans le dépôt, pour savoir ce qui a bloqué
        ecrire_erreur(f"{type(e).__name__}: {str(e)[:300]}")
        print(f"GJP : échec ({type(e).__name__}: {str(e)[:300]})")
        return 1


def telecharger_tout() -> int:
    erreurs = []
    with httpx.Client(headers={"User-Agent": UA}, timeout=300, follow_redirects=True) as c:
        sommes_f = DOSSIER / "SHA256SUMS.txt"
        if not sommes_f.exists():
            telecharger(c, "SHA256SUMS.txt", sommes_f)
        sommes = lire_sommes(sommes_f.read_text(encoding="utf-8"))
        for nom in FICHIERS:
            if nom == "SHA256SUMS.txt":
                continue
            dest = DOSSIER / nom
            attendu = sommes.get(nom)
            if dest.exists() and (attendu is None or empreinte(dest) == attendu):
                continue
            for essai in range(3):
                try:
                    time.sleep(2)                                    # politesse envers Zenodo
                    telecharger(c, nom, dest)
                    break
                except Exception as e:
                    if essai == 2:
                        erreurs.append(f"{nom} : {type(e).__name__}")
                    time.sleep(10 * (essai + 1))
            if dest.exists() and attendu and empreinte(dest) != attendu:
                erreurs.append(f"{nom} : empreinte différente")
                dest.unlink()
    DOC.mkdir(parents=True, exist_ok=True)
    for nom in COPIES:
        if (DOSSIER / nom).exists():
            shutil.copyfile(DOSSIER / nom, DOC / nom)
    import pyarrow.parquet as pq
    schema = {}
    for f in sorted(DOSSIER.glob("*.parquet")):
        try:
            m = pq.ParquetFile(f)
            schema[f.name] = {"lignes": m.metadata.num_rows, "octets": f.stat().st_size,
                              "colonnes": {x.name: str(x.type) for x in m.schema_arrow}}
        except Exception as e:
            schema[f.name] = {"erreur": type(e).__name__}
    SCHEMA.write_text(json.dumps({"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                                  "source": "Kabra 2026, Zenodo 10.5281/zenodo.24846477 v1.1.0, données CC0 1.0",
                                  "dossier": str(DOSSIER), "erreurs": erreurs, "fichiers": schema},
                                 ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"GJP : {len(schema)} fichiers Parquet, {len(erreurs)} erreur(s) {erreurs[:5]}")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(principal())
