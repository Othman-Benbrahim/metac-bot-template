# Transférée depuis .github/workflows/collecte_feux.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run --with shapely python collecte_feux.py || e=1; exit \$e"
FICHIERS="registre/feux-jours.txt registre/feux.csv"
MESSAGE="feux"
DUREE_MAX="60m"
