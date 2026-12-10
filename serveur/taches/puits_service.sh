# 2026-12-10 (essai préenregistré réussi : preenregistrements/puits-moteur.md ; accord de l'auteur, 10 h 01) : mise en
# service du puits dans l'espace « actualité ». Premier versement de tout le puits (~40 000 articles : lien, titre, date,
# site, noms ; jamais le texte) et calcul de tous leurs vecteurs ; ensuite la tâche de nuit recherche_index suit seule
# (~4 000 articles par jour). Lancé une fois à la main, hors du créneau 22 h 05 – 0 h 41.
COMMANDE="uv run python -u recherche_index.py && uv run python -u recherche_hybride.py vecteurs 100000"
FICHIERS=""
MESSAGE="mise en service du puits dans le moteur"
DUREE_MAX="100m"
