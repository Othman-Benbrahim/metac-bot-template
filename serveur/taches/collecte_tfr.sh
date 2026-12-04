# Transférée depuis .github/workflows/collecte_tfr.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_tfr.py || e=1; exit \$e"
FICHIERS="registre/faa-tfr.jsonl"
MESSAGE="tfr"
DUREE_MAX="30m"
