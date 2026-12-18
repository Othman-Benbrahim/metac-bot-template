# 2026-12-09 (décision de l'auteur : toutes les automatisations passent par le serveur) : score de nuit, issues et sondes,
# auparavant workflow GitHub « Score du bot alphabet » à 1 h 47 UTC (devenu manuel, en secours).
COMMANDE="bash serveur/score_nuit.sh"
# 2026-12-18 : liste explicite (FICHIERS="registre" emportait les fichiers des autres tâches, ex. rss-villes.csv) ;
# relevée sur les commits « issues et score » et les sorties des scripts de serveur/score_nuit.sh. Un oubli apparaît
# dans le journal de la tâche (« HORS_FICHIERS »).
FICHIERS="registre/score.json registre/issues.jsonl registre/issues-autres.jsonl registre/correction-retro.json
 registre/couverture-numerique.json registre/choix-multiple-ancre.json registre/suivi-liens.json registre/suivi-cotes.json
 registre/sonde-cotes.json registre/sondes-etat.json registre/carte-lacunes.json registre/carte-couverture.json
 registre/verification-relations.json registre/juge-etat.json registre/alarme-nuisance.json registre/pepiniere.json
 registre/episodes.csv registre/lambda-appris-*.json registre/angles-morts-briques.json"
MESSAGE="issues et score"
DUREE_MAX="60m"
