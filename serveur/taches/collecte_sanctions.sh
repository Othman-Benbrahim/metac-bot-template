# Transférée depuis .github/workflows/collecte_sanctions.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_sanctions.py || e=1; exit \$e"
FICHIERS="registre/sanctions-couverture.txt registre/sanctions.csv"
MESSAGE="sanctions"
DUREE_MAX="30m"
