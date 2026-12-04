# 2026-12-04 (décision de l'auteur) : relevé de la place disque, puis sauvegarde des DONNÉES sur Hugging Face (dépôt
# privé HF_SAUVEGARDE ; serveur/sauvegarde_hf.py). Chaque nuit.
COMMANDE="e=0; uv run python serveur/disque.py || e=1; uv run --with huggingface_hub==0.26.2 python serveur/sauvegarde_hf.py || e=1; exit \$e"
FICHIERS="registre/serveur-disque.json registre/sauvegarde-hf.json"
MESSAGE="place disque et sauvegarde Hugging Face"
DUREE_MAX="60m"
