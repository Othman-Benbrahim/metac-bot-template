# Transférée depuis .github/workflows/collecte_avions_etat.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_avions_etat.py || e=1; exit \$e"
FICHIERS="registre/avions-etat-jours.txt registre/avions-etat.csv"
MESSAGE="avions_etat"
DUREE_MAX="30m"
