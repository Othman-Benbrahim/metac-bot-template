# 2026-12-08 (préenregistrement extraction-communiques, ajout de 20 h 40) : population des décisions de quatre banques
# centrales (Fed, BCE, Banque d'Angleterre, Banque du Canada) et vérité tirée de leurs tableaux officiels de taux.
# Pages publiques, robots.txt vérifié, 2 s entre deux pages. Le tirage se fait ENSUITE (tâche extraction_tirage).
COMMANDE="uv run python -u mise_au_point/extraction_population.py population"
FICHIERS="registre/extraction-population.csv"
MESSAGE="population de l'essai d'extraction"
DUREE_MAX="20m"
