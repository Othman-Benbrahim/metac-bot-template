# 2026-12-13 (accord de l'auteur, 9 h 36 et 9 h 48) : données agrégées ACLED avec le compte « Open » de l'auteur
# (secrets ACLED_EMAIL, ACLED_PASSWORD). Gardées sur le serveur (~/donnees/acled) : rien dans le dépôt public.
COMMANDE="PYTHONPATH=. uv run python -u collecte_acled.py"
FICHIERS=""
MESSAGE="ACLED agrégé (serveur seulement)"
DUREE_MAX="60m"
