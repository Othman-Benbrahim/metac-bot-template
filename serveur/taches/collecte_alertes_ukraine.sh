# 2026-12-12 (accord de l'auteur : exploiter osint-catalog) : alertes aériennes en Ukraine, heures par oblast et par
# jour ; dépôt source lu par git clone dans /tmp puis effacé.
COMMANDE="uv run python -u collecte_alertes_ukraine.py"
FICHIERS="registre/alertes-ukraine.csv.gz"
MESSAGE="alertes aériennes en Ukraine"
DUREE_MAX="20m"
