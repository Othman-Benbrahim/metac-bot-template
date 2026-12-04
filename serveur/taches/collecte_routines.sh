# Transférée depuis .github/workflows/collecte_routines.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_routines.py || e=1; exit \$e"
FICHIERS="registre/routines-comptes.csv registre/routines-sante.csv registre/routines-vus.txt"
MESSAGE="routines"
DUREE_MAX="30m"
