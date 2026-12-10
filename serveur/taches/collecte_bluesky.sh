# 2026-12-10 (plan validé par l'auteur, 12 h 15-12 h 16) : veille Bluesky par tranches de 6 heures (comptes suivis,
# sujets, sites cités ; aucun texte gardé). Voir collecte_bluesky.py.
COMMANDE="uv run --with websockets==13.1 python -u collecte_bluesky.py"
FICHIERS="registre/bluesky-comptes.csv registre/bluesky-releves.csv registre/bluesky"
MESSAGE="bluesky"
DUREE_MAX="45m"
