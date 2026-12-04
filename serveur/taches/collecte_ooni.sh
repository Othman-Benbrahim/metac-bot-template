# Transférée depuis .github/workflows/collecte_ooni.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_ooni.py || e=1; exit \$e"
FICHIERS="registre/ooni-censure.csv registre/ooni-jours.txt"
MESSAGE="ooni"
DUREE_MAX="180m"
