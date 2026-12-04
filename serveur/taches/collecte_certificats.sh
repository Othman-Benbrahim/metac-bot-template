# Transférée depuis .github/workflows/collecte_certificats.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_certificats.py || e=1; exit \$e"
FICHIERS="registre/certificats-etat.json registre/certificats.jsonl"
MESSAGE="certificats"
DUREE_MAX="30m"
