# Transférée depuis .github/workflows/collecte_radar.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_radar.py || e=1; exit \$e"
FICHIERS="registre/radar-coupures.csv registre/radar-couverture.txt"
MESSAGE="radar"
DUREE_MAX="15m"
