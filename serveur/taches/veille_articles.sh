# 2026-12-08 (demande de l'auteur : « passer par le serveur, car parfois GitHub est capricieux ») : veille d'articles
# (arXiv, GitHub, Zenodo, DAIR.AI) chaque matin, notification sur le téléphone avec le lien du fichier. Remplace
# l'horaire du workflow GitHub « Veille d'articles », qui reste lançable à la main en secours.
COMMANDE="python3 -u veille_articles.py --jours 2 --avis"
FICHIERS="veille"
MESSAGE="veille"
DUREE_MAX="30m"
