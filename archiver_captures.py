"""Archive les recherches capturées en direct dans un dépôt Hugging Face PRIVÉ (bot 0.10.297).

Décision d'auteur du 2026-11-18, 22 h 14 (« oui, je te suis ») : le cache de GitHub Actions n'est pas un stockage
durable ; l'archive va sur Hugging Face. Les textes sont des extraits d'articles qui ne nous appartiennent pas : on
les garde pour nos bancs, on ne les republie JAMAIS. D'où :
- un dépôt SÉPARÉ du jeu public (par défaut « alphabet-captures », variable HF_CAPTURES), créé privé ;
- garde-fou : avant tout envoi ou toute lecture, le dépôt est relu chez Hugging Face ; s'il n'est pas privé, RIEN
  n'est envoyé ;
- seuls les fichiers absents de l'archive partent ; aucune erreur ne remonte au passage du bot.

2026-12-05 (décision de l'auteur, après la perte de la recherche gelée des bancs, effacée par GitHub au bout de 7 jours
sans usage) : le même dépôt privé garde aussi la recherche gelée des bancs (sous-dossier « jugement ») ; chaque banc
complète son cache depuis l'archive avant de lire, et y envoie ce qu'il a gelé de neuf. Le serveur Oracle en garde une
troisième copie (serveur/taches/copie_recherches.sh).

    python archiver_captures.py                                                                         # tournoi
    python archiver_captures.py --dossier cache/recherche-jugement --sous-dossier jugement             # archiver
    python archiver_captures.py --dossier cache/recherche-jugement --sous-dossier jugement --restaurer # compléter
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

DOSSIER = Path(os.environ.get("ALPHABET_CAPTURE_DOSSIER", "cache/recherche-tournoi"))
SOUS_DOSSIER = "recherches"


def depot_complet(api, nom: str) -> str:
    return nom if "/" in nom else f"{api.whoami()['name']}/{nom}"


def a_envoyer(locaux: list[str], distants: set[str], sous: str = SOUS_DOSSIER) -> list[str]:
    return sorted(f for f in locaux if f"{sous}/{f}" not in distants)


def verifier_prive(api, depot: str) -> None:
    if not api.repo_info(depot, repo_type="dataset").private:            # garde-fou : jamais d'envoi en public
        raise RuntimeError(f"le dépôt {depot} n'est pas privé : rien n'est envoyé")


def archiver(api, nom: str, dossier: Path = DOSSIER, sous: str = SOUS_DOSSIER) -> int:
    depot = depot_complet(api, nom)
    api.create_repo(depot, repo_type="dataset", private=True, exist_ok=True)
    verifier_prive(api, depot)
    locaux = sorted(p.name for p in dossier.glob("*.txt")) if dossier.is_dir() else []
    nouveaux = a_envoyer(locaux, set(api.list_repo_files(depot, repo_type="dataset")), sous)
    if not nouveaux:
        return 0
    api.upload_folder(folder_path=str(dossier), repo_id=depot, repo_type="dataset", path_in_repo=sous,
                      allow_patterns=nouveaux,
                      commit_message=f"{len(nouveaux)} recherche(s) ({sous}) (GitHub {os.environ.get('GITHUB_SHA', '')[:7]})")
    return len(nouveaux)


def restaurer(api, nom: str, dossier: Path, sous: str) -> int:
    """Télécharge dans `dossier` les fichiers .txt de l'archive (sous-dossier `sous`) qui n'y sont pas encore."""
    from huggingface_hub import hf_hub_download
    depot = depot_complet(api, nom)
    verifier_prive(api, depot)
    dossier.mkdir(parents=True, exist_ok=True)
    locaux = {p.name for p in dossier.glob("*.txt")}
    manquants = sorted(f for f in api.list_repo_files(depot, repo_type="dataset")
                       if f.startswith(sous + "/") and f.endswith(".txt") and f.split("/", 1)[1] not in locaux)
    for f in manquants:
        chemin = hf_hub_download(depot, f, repo_type="dataset", token=api.token)
        (dossier / f.split("/", 1)[1]).write_bytes(Path(chemin).read_bytes())
    return len(manquants)


def principal(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--dossier", default=str(DOSSIER))
    a.add_argument("--sous-dossier", default=SOUS_DOSSIER)
    a.add_argument("--restaurer", action="store_true")
    o = a.parse_args(argv)
    jeton, nom = os.environ.get("HF_TOKEN"), os.environ.get("HF_CAPTURES") or "alphabet-captures"
    if not jeton:
        print("::warning::HF_TOKEN absent : archive Hugging Face des recherches ni lue ni complétée.")
        return 0
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=jeton)
        if o.restaurer:
            n = restaurer(api, nom, Path(o.dossier), o.sous_dossier)
            print(f"Archive Hugging Face (privée) : {n} recherche(s) rapatriée(s) dans {o.dossier}.")
        else:
            n = archiver(api, nom, Path(o.dossier), o.sous_dossier)
            print(f"Archive Hugging Face (privée) : {n} nouvelle(s) recherche(s) ({o.sous_dossier}).")
    except Exception as e:                                   # n'empêche jamais un passage de s'enregistrer
        print(f"::warning::archive Hugging Face des recherches impossible : {type(e).__name__}: {str(e)[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
