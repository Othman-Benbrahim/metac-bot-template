# 2026-12-10 (accord de l'auteur, 7 h 10 et 7 h 12) : essai préenregistré « le puits dans le moteur »
# (preenregistrements/puits-moteur.md). Copie l'index et les vecteurs, verse le puits du 26/11 au 10/12 dans la copie
# (~41 000 articles : lien, titre, date, site, noms ; jamais le texte), calcule leurs vecteurs, juge C contre CP à
# l'aveugle sur 60 questions, puis efface les copies. Un seul passage. L'index en service n'est pas touché.
COMMANDE="uv run python -u mise_au_point/puits_moteur.py banc"
FICHIERS="registre/puits-moteur.json"
MESSAGE="banc du puits dans le moteur"
DUREE_MAX="120m"
