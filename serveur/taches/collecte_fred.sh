# Transférée depuis .github/workflows/collecte_fred.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_fred.py || e=1; uv run python -u collecte_rougeole.py || true; exit \$e"
FICHIERS="registre/fred.csv registre/rougeole-cdc.csv"
MESSAGE="fred"
DUREE_MAX="30m"
