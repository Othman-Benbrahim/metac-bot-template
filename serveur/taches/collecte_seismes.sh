# Transférée depuis .github/workflows/collecte_seismes.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_seismes.py || e=1; exit \$e"
FICHIERS="registre/seismes-usgs.csv"
MESSAGE="seismes"
DUREE_MAX="30m"
