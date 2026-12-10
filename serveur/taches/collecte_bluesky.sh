# 2026-12-10 (plan validé par l'auteur, 12 h 15-12 h 16) : publication de la veille Bluesky. La collecte elle-même tourne
# hors du verrou commun (serveur/bluesky.sh, toutes les 3 heures) ; cette tâche courte recopie ses fichiers publics
# (comptes, sujets par heure, sites cités, relevés ; aucun texte) dans registre/ et les publie.
COMMANDE="mkdir -p registre/bluesky && cp -a \$HOME/alphabet/bluesky/public/. registre/ && tail -n 4 \$HOME/alphabet/journaux/bluesky.log"
FICHIERS="registre/bluesky-comptes.csv registre/bluesky-releves.csv registre/bluesky"
MESSAGE="bluesky"
DUREE_MAX="5m"
