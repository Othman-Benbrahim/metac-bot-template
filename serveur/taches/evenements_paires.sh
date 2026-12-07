# 2026-12-07 (accord de l'auteur, 19 h 20) : tire les 30 paires d'articles que l'auteur jugera (« même fait ? ») pour
# fixer le seuil des événements (preenregistrements/evenements.md). Titres et liens d'articles publics seulement.
COMMANDE="uv run python -u evenements.py paires"
FICHIERS="registre/evenements-paires.json"
MESSAGE="paires à juger pour les événements"
DUREE_MAX="15m"
