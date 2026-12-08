# 2026-12-08 (demande de l'auteur : « passer par le serveur, car parfois GitHub est capricieux ») : veille d'articles
# (arXiv, GitHub, Zenodo, DAIR.AI) chaque matin ; ticket GitHub (e-mail à l'auteur, jeton VEILLE_JETON_GITHUB limité aux
# tickets de ce dépôt) et notification sur le téléphone serveur. Remplace
# l'horaire du workflow GitHub « Veille d'articles », qui reste lançable à la main en secours.
COMMANDE="python3 -u veille_articles.py --jours 2 --ticket --avis"
FICHIERS="veille"
MESSAGE="veille"
DUREE_MAX="30m"
