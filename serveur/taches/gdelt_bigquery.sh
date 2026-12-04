# Transférée depuis .github/workflows/gdelt_bigquery.yaml (2026-12-04). Requête de nuit (questions ouvertes, 30 jours),
# puis le lundi les gestes de la carte (dyades_carte). Plafonds BigQuery tenus par gdelt_bq.py.
COMMANDE="e=0; uv run --with google-cloud-bigquery==3.27.0 python -u gdelt_bq.py --mode nuit || e=1; if [ \"\$(date -u +%u)\" = 1 ]; then uv run --with google-cloud-bigquery==3.27.0 python -u gdelt_bq.py --mode dyades_carte || e=1; fi; exit \$e"
FICHIERS="registre/gdelt-bq-tournoi.json registre/gdelt-dyades-carte.json registre/bigquery-compteur.json"
MESSAGE="GDELT par BigQuery"
DUREE_MAX="30m"
