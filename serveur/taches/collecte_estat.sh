# Transférée depuis .github/workflows/collecte_estat.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_estat.py || e=1; exit \$e"
FICHIERS="registre/estat-meta-tokyo.json registre/estat-tableaux-tokyo.json registre/estat-tokyo-cpi.csv"
MESSAGE="estat"
DUREE_MAX="20m"
