# 2026-12-13 (accord de l'auteur, 21 h 59 et 22 h 01) : seule sortie publique des données ACLED, un cran de 0 à 3 par
# pays (changement par rapport à son propre passé, aucun chiffre) ; les séries restent sur le serveur.
COMMANDE="PYTHONPATH=. uv run python -u tension_acled.py"
FICHIERS="registre/acled-tension.json"
MESSAGE="ACLED : crans de tension par pays (aucun chiffre publié)"
DUREE_MAX="15m"
