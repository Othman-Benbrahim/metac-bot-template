# 2026-12-10 : copie de l'index de recherche dans la sauvegarde Hugging Face, hors du dimanche. La copie du dimanche a été
# ajoutée le 2026-12-06, après la sauvegarde de ce jour-là ; l'essai mensuel de restauration du 9 (lecteur-local) a donc
# échoué faute de copie. Lancé à la main ; ne touche à rien d'autre que la sauvegarde.
COMMANDE="SAUVEGARDE_INDEX=1 uv run --with huggingface_hub==0.26.2 python serveur/sauvegarde_hf.py"
FICHIERS="registre/sauvegarde-hf.json"
MESSAGE="sauvegarde Hugging Face avec copie de l'index"
DUREE_MAX="60m"
