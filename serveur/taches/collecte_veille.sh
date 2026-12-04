# Transférée depuis .github/workflows/collecte_veille.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u veille.py || e=1; exit \$e"
FICHIERS="registre/veille-flux.json"
MESSAGE="veille"
DUREE_MAX="20m"
