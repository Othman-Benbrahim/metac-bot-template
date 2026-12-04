"""Publication du jeu de questions de jugement sur Hugging Face (repris tel quel du workflow publier_hugging_face.yaml,
2026-12-04). Dépôt créé PRIVÉ. Sans HF_TOKEN ou HF_DATASET : rien publié, pas d'erreur."""
import os
import sys

from huggingface_hub import HfApi

jeton, depot, v = os.environ.get("HF_TOKEN"), os.environ.get("HF_DATASET"), os.environ["VERSION"]
if not jeton or not depot:
    print("secret HF_TOKEN ou variable HF_DATASET manquant : jeu construit, rien publié")
    sys.exit(0)
api = HfApi(token=jeton)
if "/" not in depot:
    depot = f"{api.whoami()['name']}/{depot}"
depot = api.create_repo(depot, repo_type="dataset", private=True, exist_ok=True).repo_id
api.upload_folder(folder_path=f"donnees/jeu-jugement/{v}", repo_id=depot, repo_type="dataset",
                  commit_message=f"jeu de questions de jugement {v} (depuis le serveur)")
try:
    api.create_tag(depot, tag=v, repo_type="dataset", exist_ok=True)
except Exception as e:
    print(f"étiquette {v} non posée : {e}")
print(f"Publié : https://huggingface.co/datasets/{depot} (version {v})")
