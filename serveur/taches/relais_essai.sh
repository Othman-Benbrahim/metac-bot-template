# 2026-12-04 : essai du harnais SANS rien lancer ni poster : affiche ce que déciderait le relais du bot (questions en
# attente depuis 45 minutes, passage GitHub en cours ou non) et l'état du marqueur. À lancer par « Serveur Oracle :
# lancer une tâche ».
COMMANDE="uv run python relais_bot.py decider; echo \"(mode affiché ci-dessus = le relais lancerait le bot ; rien = non)\"; uv run python relais_bot.py github; echo \"code GitHub : \$? (0 = aucun passage GitHub, le relais pourrait partir ; 1 = passage en cours ; 2 = injoignable)\"; uv run python relais_bot.py actif; true"
FICHIERS=""
MESSAGE="essai du relais"
DUREE_MAX="10m"
