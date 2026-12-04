# Transférée depuis .github/workflows/collecte_series_publiques.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_series_publiques.py || e=1; exit \$e"
FICHIERS="registre/series-publiques.csv"
MESSAGE="series_publiques"
DUREE_MAX="40m"
