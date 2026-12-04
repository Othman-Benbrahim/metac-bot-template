# Transférée depuis .github/workflows/collecte_prix_alimentaires.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_prix_alimentaires.py || e=1; exit \$e"
FICHIERS="registre/prix-alimentaires.csv"
MESSAGE="prix_alimentaires"
DUREE_MAX="15m"
