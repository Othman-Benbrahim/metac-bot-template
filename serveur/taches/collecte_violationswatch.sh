# Transférée depuis .github/workflows/collecte_violationswatch.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_violationswatch.py || e=1; exit \$e"
FICHIERS="registre/violationswatch-comptes.csv"
MESSAGE="violationswatch"
DUREE_MAX="10m"
