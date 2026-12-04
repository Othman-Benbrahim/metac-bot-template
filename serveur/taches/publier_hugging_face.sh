# Transférée depuis .github/workflows/publier_hugging_face.yaml (2026-12-04) : jeu de questions de jugement du mois,
# enregistré dans le dépôt puis publié (PRIVÉ) sur Hugging Face si HF_TOKEN et HF_DATASET existent.
COMMANDE="V=\$(date -u +%Y-%m); e=0; uv run python banc_jugement.py > /dev/null || e=1; uv run python jeu_donnees.py --version \$V || e=1; VERSION=\$V uv run --with huggingface_hub==0.26.2 python serveur/publier_hf.py || e=1; exit \$e"
FICHIERS="donnees/jeu-jugement registre/jugement-questions.jsonl registre/banc-jugement.json"
MESSAGE="jeu de questions de jugement"
DUREE_MAX="60m"
