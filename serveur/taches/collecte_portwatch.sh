# Transférée depuis .github/workflows/collecte_portwatch.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_portwatch.py || e=1; exit \$e"
FICHIERS="registre/portwatch-detroits.csv registre/portwatch-historique.csv registre/portwatch-ports.csv registre/portwatch-reference.csv"
MESSAGE="portwatch"
DUREE_MAX="60m"
