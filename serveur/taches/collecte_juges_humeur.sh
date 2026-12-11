# 2026-12-11 (préenregistrement juges-humeur validé par l'auteur à 8 h 56) : décisions d'asile des tribunaux de
# l'immigration (EOIR, fichier FOIA de plusieurs gigaoctets, téléchargé puis effacé), météo NOAA des villes de tribunal,
# résultats de la NFL. Voir collecte_juges_humeur.py. Passage unique (pas de cron).
COMMANDE="uv run python -u collecte_juges_humeur.py"
FICHIERS="registre/juges-decisions.csv.gz registre/juges-meteo.csv.gz registre/juges-nfl.csv registre/juges-collecte.json"
MESSAGE="donnees juges-humeur"
DUREE_MAX="90m"
