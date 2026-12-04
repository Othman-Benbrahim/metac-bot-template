# Transférée depuis .github/workflows/collecte_agro.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_agro.py || e=1; exit \$e"
FICHIERS="registre/era5land-points.csv registre/secheresse-usdm.csv"
MESSAGE="agro"
DUREE_MAX="240m"
