# Transférée depuis .github/workflows/collecte_congres.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_congres.py || e=1; exit \$e"
FICHIERS="registre/congres-nominations.jsonl registre/congres-reunions.jsonl"
MESSAGE="congres"
DUREE_MAX="30m"
