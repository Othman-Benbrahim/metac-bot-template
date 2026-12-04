# Transférée depuis .github/workflows/collecte_recit_russe.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_recit_russe.py || e=1; exit \$e"
FICHIERS="registre/recit-russe.csv"
MESSAGE="recit_russe"
DUREE_MAX="150m"
