# Transférée depuis .github/workflows/lecture_cartes.yaml (2026-12-04) : cartes publiées, mensuel (premier lundi).
COMMANDE="e=0; uv run python -u lecture_cartes.py || e=1; uv run python -u analyse_cartes.py || e=1; exit \$e"
FICHIERS="registre/cartes"
MESSAGE="lecture des cartes"
DUREE_MAX="30m"
