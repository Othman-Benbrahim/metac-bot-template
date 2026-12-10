# 2026-12-10 : passage de la veille Bluesky lancé à la main (même script que la crontab, hors verrou commun), puis
# publication. Pour un essai ; d'ordinaire la crontab s'en charge.
COMMANDE="bash serveur/bluesky.sh; mkdir -p registre/bluesky && cp -a \$HOME/alphabet/bluesky/public/. registre/ && tail -n 4 \$HOME/alphabet/journaux/bluesky.log"
FICHIERS="registre/bluesky-comptes.csv registre/bluesky-releves.csv registre/bluesky"
MESSAGE="bluesky (à la main)"
DUREE_MAX="55m"
