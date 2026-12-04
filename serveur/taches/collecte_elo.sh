# Transférée depuis .github/workflows/collecte_elo.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_tennis_wiki.py || true; uv run python -u collecte_football.py || true; uv run python -u collecte_elo.py || e=1; exit \$e"
FICHIERS="registre/elo registre/football registre/tennis-wiki"
MESSAGE="elo"
DUREE_MAX="45m"
