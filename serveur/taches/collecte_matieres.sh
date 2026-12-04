# Transférée depuis .github/workflows/collecte_matieres.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run --with openpyxl python collecte_matieres.py || e=1; exit \$e"
FICHIERS="registre/matieres"
MESSAGE="matieres"
DUREE_MAX="60m"
