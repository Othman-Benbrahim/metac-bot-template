# 2026-12-11 (accord de l'auteur, 20 h 07) : historique des gestes entre les paires de la carte, de 2015 au début de la
# fenêtre glissante (BigQuery, une requête ; plafond et compteur mensuel tenus par gdelt_bq.py).
COMMANDE="uv run --with google-cloud-bigquery==3.27.0 python -u gdelt_bq.py --mode dyades_carte_long"
FICHIERS="registre/gdelt-dyades-carte-long.json registre/bigquery-compteur.json"
MESSAGE="GDELT gestes, historique long"
DUREE_MAX="60m"
