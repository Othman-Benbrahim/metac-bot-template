# 2026-12-09 (accord de l'auteur, 20 h 34) : essai préenregistré « mots-clés de la page entière »
# (preenregistrements/motscles-pages.md). Lit les pages du champ (actualité, 23/09–06/12), robots.txt respecté, une page
# par site toutes les 2 s ; garde 25 mots-clés par page dans une colonne séparée, jamais le texte. Relançable : s'arrête
# après 55 min ; le fichier de suivi donne ce qui reste. Lancé à la main, hors du créneau 22 h 05 – 0 h 41.
COMMANDE="uv run --with yake==0.7.3 --with trafilatura==2.4.0 --with langdetect==1.0.9 python -u mise_au_point/motscles_pages.py extraire 55"
FICHIERS="registre/motscles-pages-extraction.json"
MESSAGE="extraction des mots-clés de page"
DUREE_MAX="65m"
