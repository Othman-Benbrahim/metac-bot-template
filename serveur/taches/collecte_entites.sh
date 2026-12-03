# Transférée depuis .github/workflows/collecte_entites.yaml (entités, successions des chefs depuis 1990 ; Wikidata).
# Les deux étapes tournent même si la première échoue, comme sur GitHub (if: always()).
COMMANDE="e=0; uv run python -u collecte_entites.py || e=1; uv run python -u collecte_successions.py || e=1; exit \$e"
FICHIERS="registre/entites registre/successions"
MESSAGE="entités"
DUREE_MAX="90m"
