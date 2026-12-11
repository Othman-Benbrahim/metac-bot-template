# 2026-12-11 (accord de l'auteur, 20 h 07 : reconstitution de l'historique) : sonde des fichiers annuels par pays de
# FIRMS (archive publique) ; en-têtes seulement (HEAD), aucune donnée gardée.
COMMANDE="bash -c 'for u in https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/2019/viirs-snpp_2019_Ukraine.csv https://firms.modaps.eosdis.nasa.gov/data/country/zips/viirs-snpp_2019_all_countries.zip https://firms.modaps.eosdis.nasa.gov/data/country/modis/2019/modis_2019_Ukraine.csv https://firms.modaps.eosdis.nasa.gov/robots.txt; do echo \"== \$u\"; curl -sSI -L --max-time 60 -A alphabet-situationnel-bot \"\$u\" | grep -iE \"^HTTP|content-length|content-type\"; done; curl -s --max-time 30 https://firms.modaps.eosdis.nasa.gov/robots.txt | head -20'"
FICHIERS=""
MESSAGE="sonde FIRMS"
DUREE_MAX="5m"
