# Transférée depuis .github/workflows/collecte_conflictforecast.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_conflictforecast.py || e=1; uv run python banc_conflictforecast.py || e=1; exit \$e"
FICHIERS="registre/banc-conflictforecast.json registre/conflictforecast.csv"
MESSAGE="conflictforecast"
DUREE_MAX="90m"
