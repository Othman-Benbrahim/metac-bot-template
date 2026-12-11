# 2026-12-11 (décision de l'auteur, 18 h 01) : prix alimentaires de marché du PAM (HDX), résumés par mois, pays et
# denrée ; fichiers annuels lus dans /tmp puis effacés (pas de gros fichiers sur le serveur).
COMMANDE="uv run python -u collecte_pam.py"
FICHIERS="registre/pam"
MESSAGE="prix alimentaires du PAM"
DUREE_MAX="120m"
