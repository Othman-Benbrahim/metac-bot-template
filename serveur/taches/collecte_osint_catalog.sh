# 2026-12-12 (accord de l'auteur : prendre tout ce qui peut l'être dans osint-catalog) : Crowd Counting Consortium
# (manifestations aux États-Unis, fichiers lus dans /tmp puis effacés) et liste britannique des sanctions.
COMMANDE="PYTHONPATH=. uv run python -u collecte_osint_catalog.py"
FICHIERS="registre/ccc-manifestations.csv registre/sanctions-uk.csv"
MESSAGE="CCC et sanctions britanniques"
DUREE_MAX="60m"
