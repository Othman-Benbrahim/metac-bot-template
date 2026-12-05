# 2026-12-05 (décision de l'auteur) : révisions du Good Judgment Project (Kabra 2026, Zenodo, CC0) téléchargées sur le
# disque du serveur ; seuls les fichiers absents ou abîmés repartent (vérification SHA-256). Chaque jour, presque rien
# à faire une fois les fichiers en place.
COMMANDE="uv run --with pyarrow==26.0.0 python -u serveur/donnees_gjp.py"
FICHIERS="registre/gjp-schema.json donnees/gjp-revisions/README.md donnees/gjp-revisions/data_dictionary.csv donnees/gjp-revisions/LICENSE.md donnees/gjp-revisions/CITATION.cff"
MESSAGE="révisions du Good Judgment Project (schéma)"
DUREE_MAX="45m"
