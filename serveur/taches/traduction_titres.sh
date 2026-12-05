# 2026-12-05 (décisions de l'auteur 17 h 18 - 17 h 36) : titres de l'index de recherche traduits en français par
# MyMemory (gratuit, sans modèle payant), gardés dans l'index, quota consommé au fur et à mesure (45 000 caractères par
# jour au plus). Ne fait rien tant que le secret MYMEMORY_EMAIL n'est pas sur le serveur.
COMMANDE="uv run --with langdetect==1.0.9 --with ctranslate2==4.6.0 --with sentencepiece==0.2.0 python -u traduction_titres.py"
FICHIERS=""
MESSAGE="traduction des titres"
DUREE_MAX="20m"
