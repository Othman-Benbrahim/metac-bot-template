# 2026-12-08 (demande de l'auteur : « passer par le serveur, car parfois GitHub est capricieux ») : veille d'articles
# (arXiv, GitHub, Zenodo, DAIR.AI) chaque matin ; ticket GitHub (e-mail à l'auteur, jeton VEILLE_JETON_GITHUB limité aux
# tickets de ce dépôt) et notification sur le téléphone serveur. Remplace
# l'horaire du workflow GitHub « Veille d'articles », qui reste lançable à la main en secours.
COMMANDE="python3 -u veille_articles.py --jours 2 --avis"
FICHIERS="veille"
MESSAGE="veille"
DUREE_MAX="30m"
# 2026-12-09 : plus de --ticket ici (un ticket ouvert avec le jeton de l'auteur ne lui envoie pas d'e-mail) ; le push de
# veille/semaine-<jour>.md déclenche le workflow « Ticket de la veille », qui ouvre le ticket au nom de GitHub Actions.
