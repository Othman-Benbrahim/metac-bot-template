# 2026-12-09 : pourquoi registre/calendrier-eurostat.csv n'a jamais été écrit (collecte_rss, étape Eurostat). Lance la
# collecte Eurostat seule et enregistre le fichier si elle réussit ; affiche aussi ses derniers messages dans collecte_rss.
COMMANDE="grep -iE 'eurostat|robots|indicateur' ~/alphabet/journaux/collecte_rss.log | sed -E 's#(https?://[^/ ]+)[^ ]*#\1/…#g' | tail -4; uv run python collecte_eurostat_calendrier.py 2>&1 | tail -4"
FICHIERS="registre/calendrier-eurostat.csv"
MESSAGE="calendrier Eurostat"
DUREE_MAX="5m"
