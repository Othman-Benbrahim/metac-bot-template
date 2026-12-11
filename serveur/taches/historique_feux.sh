# 2026-12-11 (accord de l'auteur, 20 h 07) : reconstitution de l'historique des feux (FIRMS, 2012 →) des pays de la
# carte ; fichiers annuels lus dans /tmp puis effacés.
COMMANDE="uv run python -u collecte_historique.py feux"
FICHIERS="registre/feux-historique.csv registre/historique-cases.json"
MESSAGE="historique feux"
DUREE_MAX="180m"
