# Transférée depuis .github/workflows/collecte_nowcast_inflation.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_nowcast_inflation.py || e=1; exit \$e"
FICHIERS="registre/nowcast-inflation.csv"
MESSAGE="nowcast_inflation"
DUREE_MAX="10m"
