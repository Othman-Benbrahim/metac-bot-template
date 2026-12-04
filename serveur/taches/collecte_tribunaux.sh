# Transférée depuis .github/workflows/collecte_tribunaux.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_tribunaux.py || e=1; exit \$e"
FICHIERS="registre/tribunaux-dossiers.jsonl"
MESSAGE="tribunaux"
DUREE_MAX="30m"
