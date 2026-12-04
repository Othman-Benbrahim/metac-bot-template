# Transférée depuis .github/workflows/collecte_ucdb.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_ucdb.py || e=1; uv run --with geonamescache==3.0.2 python -u mise_au_point/ucdb_pays.py || e=1; exit \$e"
FICHIERS="registre/ucdb"
MESSAGE="ucdb"
DUREE_MAX="20m"
