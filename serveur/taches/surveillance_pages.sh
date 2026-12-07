# 2026-12-07 (accord de l'auteur, « On l'installe sur Oracle ») : pages officielles qui trancheront les moments des
# 14 prochains jours, surveillées par changedetection.io (serveur/surveillance_service.sh). robots.txt vérifié avant
# chaque ajout ; notification neutre sur le téléphone quand une page change près de son moment ; titres, liens et dates
# des changements gardés pour l'index (jamais le texte). État privé : ~/alphabet/recherche/pages-qui-tranchent.json.
COMMANDE="uv run python -u surveillance_pages.py"
FICHIERS=""
MESSAGE="pages qui tranchent"
DUREE_MAX="15m"
