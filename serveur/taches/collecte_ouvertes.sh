# Transférée depuis .github/workflows/collecte_ouvertes.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_ouvertes.py || e=1; exit \$e"
FICHIERS="registre/ouvertes.csv"
MESSAGE="ouvertes"
DUREE_MAX="30m"
