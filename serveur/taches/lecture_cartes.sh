# Transférée depuis .github/workflows/lecture_cartes.yaml (2026-12-04) : cartes publiées, mensuel (premier lundi).
# 2026-12-09 : suivie de la brique de conflit (sur GitHub, workflow_run de brique_conflit.yaml ; oubliée au transfert).
COMMANDE="if [ \"\$(date -u +%d)\" -gt 07 ]; then echo \"pas le premier lundi du mois : rien à faire\"; exit 0; fi; e=0; uv run python -u lecture_cartes.py || e=1; uv run python -u analyse_cartes.py || e=1; if [ ! -e registre/brique-conflit/modele.json ]; then uv run --with scikit-learn==1.5.2 python -u brique_conflit.py entrainer || e=1; fi; uv run python -u brique_conflit.py prevoir || e=1; uv run python -u brique_conflit.py noter || e=1; exit \$e"
FICHIERS="registre/cartes registre/brique-conflit"
MESSAGE="lecture des cartes"
DUREE_MAX="30m"
