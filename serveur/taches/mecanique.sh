# Transférée depuis .github/workflows/mecanique.yaml (2026-12-04) : mécanique de bascule en ombre, hebdomadaire.
COMMANDE="e=0; uv run --with google-cloud-bigquery==3.27.0 python -u gdelt_bq.py --mode manifestations_court || e=1; uv run python -u mecanique.py || e=1; exit \$e"
FICHIERS="registre/gdelt-manifestations-recentes.csv registre/mecanique-journal.csv registre/mecanique-issues.csv registre/mecanique-score.json registre/mecanique-poids.json registre/bigquery-compteur.json"
MESSAGE="mécanique"
DUREE_MAX="30m"
