# 2026-12-24 (accord de l'auteur, 10 h 43) : partie arXiv de la veille, à part, en fin de matinée (429 à 4 h 37 UTC les 23
# et 24/12, réponse en 0,45 s à 9 h 41). Les articles attendent dans veille/arxiv-attente.json et entrent dans le ticket du
# lendemain (veille_articles --arxiv-differe). Même exception (API seulement, 10 s entre requêtes, 429 = arrêt du jour).
# --jours 4 : l'API ne rend un article qu'une fois annoncé (soumis le vendredi, annoncé le lundi) ; l'attente et vus.json dédoublonnent.
COMMANDE="python3 -u veille_articles.py --jours 4 --arxiv-seul"
FICHIERS="veille/arxiv-attente.json"
MESSAGE="veille arxiv"
DUREE_MAX="30m"
