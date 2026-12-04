# Transférée depuis .github/workflows/collecte_federal_register.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_federal_register.py || e=1; exit \$e"
FICHIERS="registre/federal-register.jsonl"
MESSAGE="federal_register"
DUREE_MAX="30m"
