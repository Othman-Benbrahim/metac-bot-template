# 2026-12-06 (accord de l'auteur, 16 h 59) : autopsie de chaque prévision binaire résolue (cause classée, score contre
# le taux de base, commentaire du modèle, pistes). Ne fait rien s'il n'y a pas de nouvelle résolution. Sortie publique,
# affichée sur la page Metaculus du site de la carte.
COMMANDE="uv run python -u autopsie.py"
FICHIERS="registre/autopsies.jsonl registre/autopsies-bilan.json"
MESSAGE="autopsies des prévisions résolues"
DUREE_MAX="20m"
