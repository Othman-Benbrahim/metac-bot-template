"""Sauvegarde des DONNÉES du bot sur Hugging Face, chaque nuit, depuis le serveur Oracle (2026-12-04, décision de
l'auteur, 19 h 55 : « une sauvegarde des informations importantes, régulièrement, sur un dossier Hugging Face ; pas de
code mais les répertoires de data ; une mise en forme compatible si on réinstalle le serveur »).

- Dépôt de données PRIVÉ de l'auteur (variable HF_SAUVEGARDE, « compte/nom »), jeton HF_TOKEN. Le dépôt doit déjà
  exister et être privé : s'il est public, RIEN n'est envoyé.
- Contenu, même arborescence que le dépôt du bot (restauration : télécharger ces dossiers à la racine d'un clone) :
  registre/, briefs/, ecosystemes/, donnees/, veille/ ; et, à part, serveur/journaux/ (journaux des tâches) et
  serveur/etat/ (petits fichiers d'état du relais). JAMAIS de code, JAMAIS le fichier des clés (~/alphabet/secrets).
- Seuls les fichiers modifiés sont envoyés (Hugging Face compare les empreintes) ; l'historique des versions du dépôt
  permet de revenir à une sauvegarde antérieure si la dernière est abîmée.
- Écrit registre/sauvegarde-hf.json (date, nombre et taille des fichiers, état) pour la page Metaculus.
    python serveur/sauvegarde_hf.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DOSSIERS = ("registre", "briefs", "ecosystemes", "donnees", "veille")
BASE = Path.home() / "alphabet"
SERVEUR = {"journaux": BASE / "journaux", "etat": BASE}           # etat : seulement les fichiers relais-*
ETAT_MOTIF = "relais-*"
EXCLUS = ["**/.git/**", "**/__pycache__/**", "*.lock", "*.tmp", "**/secrets/**", "env", "**/env", ".env", "**/.env"]
SORTIE = Path("registre") / "sauvegarde-hf.json"

LISEZMOI = """# Sauvegarde des données du bot alphabet situationnel (PRIVÉE)

Copie, chaque nuit, des dossiers de DONNÉES du dépôt du bot (pas de code, pas de clés), dans la même arborescence :
`registre/`, `briefs/`, `ecosystemes/`, `donnees/`, `veille/`. Le dossier `serveur/` contient les journaux des tâches
du serveur Oracle et les petits fichiers d'état du relais du bot.

## Restaurer après une réinstallation du serveur
1. Réinstaller le serveur (workflow « Serveur Oracle : installer ») : le code revient du dépôt GitHub.
2. Si le registre du dépôt GitHub est perdu ou abîmé, télécharger ce jeu de données puis copier ses dossiers à la
   racine du clone, par exemple :
   `huggingface-cli download {depot} --repo-type dataset --local-dir sauvegarde`
   puis `cp -r sauvegarde/registre sauvegarde/briefs sauvegarde/ecosystemes sauvegarde/donnees sauvegarde/veille ~/alphabet/metac-bot-template/`
3. Les fichiers privés de la page de recherche (`serveur/recherche/`) se recopient dans `~/alphabet/recherche/` ;
   l'index (`index.sqlite.gz`, copie du dimanche) se décompresse au même endroit : `gunzip -k index.sqlite.gz`.
   Procédure complète : `serveur/RESTAURER.md` du dépôt GitHub.
4. Les journaux (`serveur/journaux/`) se recopient dans `~/alphabet/journaux/` si on veut garder l'historique.
5. Une version antérieure : onglet « Files and versions », historique des commits (ou `--revision <commit>`).

Dernière sauvegarde : {date} UTC.
"""


def secrets_connus() -> list[str]:
    """Valeurs des SECRETS du serveur (noms listés par l'installateur sur la ligne « # secrets: … » du fichier des clés ;
    les variables ordinaires ne sont pas masquées), lues telles que bash les voit (valeurs sur plusieurs lignes
    comprises), avec leurs variantes courantes (lignes, « \\n » échappés, champ private_key) : masquées dans les
    journaux envoyés."""
    import json as _json
    import subprocess
    f = BASE / "secrets" / "env"
    try:
        texte = f.read_text(encoding="utf-8")
    except OSError:
        return []
    noms = set()
    for ligne in texte.splitlines():
        if ligne.startswith("# secrets:"):
            noms = set(ligne.split(":", 1)[1].split())
    if not noms:                                   # fichier d'avant cette version : tout masquer par prudence
        noms = {l.split("=", 1)[0][7:] for l in texte.splitlines() if l.startswith("export ") and "=" in l}
    try:
        r = subprocess.run(["bash", "-c", 'source "$1" >/dev/null 2>&1; env -0', "_", str(f)],
                           capture_output=True, timeout=30)
        env = dict(x.split("=", 1) for x in r.stdout.decode("utf-8", "replace").split("\0") if "=" in x)
    except Exception:
        env = {}
    vals = set()
    for n in noms:
        v = env.get(n, "")
        if len(v) < 8:
            continue
        vals |= {v, v.replace("\n", "\\n"), _json.dumps(v)[1:-1]}
        vals |= {l.strip() for l in v.splitlines() if len(l.strip()) >= 12}
        try:
            d = _json.loads(v)
            if isinstance(d, dict):
                for k in ("private_key", "private_key_id", "client_secret", "refresh_token"):
                    if isinstance(d.get(k), str) and len(d[k]) >= 8:
                        vals |= {d[k], d[k].replace("\n", "\\n")}
                        vals |= {l.strip() for l in d[k].splitlines() if len(l.strip()) >= 12}
        except Exception:
            pass
    return sorted(vals, key=len, reverse=True)


def journaux_masques(dest: Path) -> Path:
    """Copie des journaux avec toute valeur de clé remplacée par [masqué] (un journal peut citer une adresse ou un
    jeton par erreur ; rien de secret ne quitte le serveur)."""
    vals = secrets_connus()
    dest.mkdir(parents=True, exist_ok=True)
    for f in SERVEUR["journaux"].glob("*"):
        if f.is_file():
            t = f.read_text(encoding="utf-8", errors="replace")
            for v in vals:
                t = t.replace(v, "[masqué]")
            (dest / f.name).write_text(t, encoding="utf-8")
    return dest


def taille(chemins: list[Path]) -> tuple[int, int]:
    n = o = 0
    for c in chemins:
        for f in (c.rglob("*") if c.is_dir() else [c]):
            if f.is_file() and ".git" not in f.parts:
                n, o = n + 1, o + f.stat().st_size
    return n, o


def ecrire(etat: dict) -> None:
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


JOUR_INDEX = 6                                                      # dimanche (UTC)


def copie_index(dest: Path, source: Path | None = None) -> Path | None:
    """Copie cohérente et compressée de l'index de recherche (2026-12-06, plan du second nœud validé à 21 h 10) : l'index
    garde des articles sortis des flux depuis longtemps ; le reconstruire ne les rendrait pas. Copie par l'API de
    sauvegarde de SQLite (sûre même si le service écrit pendant ce temps), puis gzip."""
    import gzip
    import shutil
    import sqlite3
    source = source or BASE / "recherche" / "index.sqlite"
    if not source.is_file():
        return None
    brut = dest.with_suffix("")
    src, dst = sqlite3.connect(f"file:{source}?mode=ro", uri=True), sqlite3.connect(brut)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()
    with brut.open("rb") as e, gzip.open(dest, "wb", compresslevel=6) as s:
        shutil.copyfileobj(e, s)
    brut.unlink()
    return dest


def principal() -> int:
    maintenant = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    jeton, depot = os.environ.get("HF_TOKEN"), os.environ.get("HF_SAUVEGARDE")
    if not jeton or not depot:
        print("HF_TOKEN ou HF_SAUVEGARDE absent : pas de sauvegarde")
        ecrire({"date": maintenant, "etat": "non configurée"})
        return 0
    from huggingface_hub import HfApi, CommitOperationAdd
    api = HfApi(token=jeton)
    try:
        info = api.repo_info(depot, repo_type="dataset")
    except Exception as e:
        print(f"::error::dépôt {depot} introuvable ou inaccessible ({type(e).__name__}) : pas de sauvegarde")
        ecrire({"date": maintenant, "etat": "échec", "raison": "dépôt inaccessible"})
        return 1
    if not getattr(info, "private", False):
        print(f"::error::le dépôt {depot} n'est PAS privé : rien n'est envoyé")
        ecrire({"date": maintenant, "etat": "échec", "raison": "dépôt non privé"})
        return 1
    presents = [Path(d) for d in DOSSIERS if Path(d).is_dir()]
    n, o = taille(presents)
    try:
        for d in presents:
            # Seulement les fichiers SUIVIS par git (même contenu que le dépôt ; rien d'ignoré par .gitignore) ; les
            # fichiers disparus du dépôt sont retirés de la sauvegarde (delete_patterns), l'historique les garde.
            suivis = subprocess.run(["git", "ls-files", "-z", "--", d.name], capture_output=True, text=True).stdout
            import glob as _glob
            motifs = [_glob.escape(f[len(d.name) + 1:]) for f in suivis.split("\0") if f.startswith(d.name + "/")]
            if not motifs:
                continue
            api.upload_folder(folder_path=str(d), path_in_repo=d.name, repo_id=depot, repo_type="dataset",
                              allow_patterns=motifs, ignore_patterns=list(EXCLUS), delete_patterns="*",
                              commit_message=f"sauvegarde {d.name} du {maintenant}")
        if SERVEUR["journaux"].is_dir():
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                api.upload_folder(folder_path=str(journaux_masques(Path(tmp) / "journaux")), path_in_repo="serveur/journaux",
                                  repo_id=depot, repo_type="dataset", ignore_patterns=list(EXCLUS), delete_patterns="*",
                                  commit_message=f"sauvegarde des journaux du serveur du {maintenant}")
        ops = [CommitOperationAdd(path_in_repo=f"serveur/etat/{f.name}", path_or_fileobj=str(f))
               for f in sorted(SERVEUR["etat"].glob(ETAT_MOTIF)) if f.is_file() and not f.name.endswith(".tmp")]
        # 2026-12-05 : jugements de pertinence de la page de recherche (requêtes de l'auteur : jamais dans le dépôt
        # public, sauvegardés seulement dans ce dépôt privé)
        for nom in ("jugements.jsonl", "affichages.jsonl", "corrections.jsonl", "sources-proposees.json", "sources-ajoutees.json", "trous.json", "sources-a-revoir.json", "etiquettes.jsonl",
                    "propositions-auteur.json", "lettres.json", "lettres-courriels.jsonl", "apports-carte.jsonl", "releves-carte.json", "moments-auteur.json"):   # 2026-12-06 (jamais lettres-secret.txt)   # 2026-12-05 : boucle des notes
            jug = BASE / "recherche" / nom
            if jug.is_file():
                ops.append(CommitOperationAdd(path_in_repo=f"serveur/recherche/{nom}", path_or_fileobj=str(jug)))
        import tempfile
        tmp_index = tempfile.TemporaryDirectory()
        if datetime.now(timezone.utc).weekday() == JOUR_INDEX or os.environ.get("SAUVEGARDE_INDEX") == "1":
            f = copie_index(Path(tmp_index.name) / "index.sqlite.gz")
            if f:
                ops.append(CommitOperationAdd(path_in_repo="serveur/recherche/index.sqlite.gz", path_or_fileobj=str(f)))
        ops.append(CommitOperationAdd(path_in_repo="LISEZMOI.md",
                                      path_or_fileobj=LISEZMOI.format(depot=depot, date=maintenant).encode("utf-8")))
        api.create_commit(depot, repo_type="dataset", operations=ops, commit_message=f"notice et état du {maintenant}")
        tmp_index.cleanup()
    except Exception as e:
        print(f"::error::sauvegarde interrompue ({type(e).__name__}: {str(e)[:200]})")
        ecrire({"date": maintenant, "etat": "échec", "raison": type(e).__name__, "fichiers": n, "octets": o})
        return 1
    ecrire({"date": maintenant, "etat": "ok", "fichiers": n, "octets": o, "dossiers": [d.name for d in presents]})
    print(f"sauvegarde envoyée : {n} fichiers, {o / 1e6:.0f} Mo (seuls les fichiers modifiés partent réellement)")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
