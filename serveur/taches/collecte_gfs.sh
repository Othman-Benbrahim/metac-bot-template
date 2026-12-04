# Transférée depuis .github/workflows/collecte_gfs.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run --with pygrib python collecte_gfs.py || e=1; exit \$e"
FICHIERS="registre/gfs-previsions.csv"
MESSAGE="gfs"
DUREE_MAX="30m"
