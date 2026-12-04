# Transférée depuis .github/workflows/collecte_acaps.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_acaps.py || e=1; exit \$e"
FICHIERS="registre/acaps-inform.csv registre/acaps-risques.csv"
MESSAGE="acaps"
DUREE_MAX="15m"
