# Transférée depuis .github/workflows/collecte_annonces_tarifs.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_annonces_tarifs.py || e=1; exit \$e"
FICHIERS="registre/annonces"
MESSAGE="annonces_tarifs"
DUREE_MAX="30m"
