# Transférée depuis .github/workflows/collecte_calendrier_nbs.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_calendrier_nbs.py || e=1; exit \$e"
FICHIERS="registre/publications-nbs-jours.txt registre/publications-nbs.csv"
MESSAGE="calendrier_nbs"
DUREE_MAX="15m"
