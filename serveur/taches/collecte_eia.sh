# Transférée depuis .github/workflows/collecte_eia.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_eia.py || e=1; exit \$e"
FICHIERS="registre/eia.csv"
MESSAGE="eia"
DUREE_MAX="30m"
