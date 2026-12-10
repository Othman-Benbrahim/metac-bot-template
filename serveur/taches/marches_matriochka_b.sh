# 2026-12-10 (préenregistrement marches-matriochka.md) : lecture UNIQUE de la confirmation B, pas avant le 2027-03-31
# (le script refuse avant cette date et refuse une seconde lecture). Lancement à la main, après le rappel du 31/03/2027.
COMMANDE="uv run python -u mise_au_point/marches_matriochka.py confirmation-b"
FICHIERS="registre/marches-matriochka-b.json"
MESSAGE="confirmation B marches-matriochka"
DUREE_MAX="30m"
