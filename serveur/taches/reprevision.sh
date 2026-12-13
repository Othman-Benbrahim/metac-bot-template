# 2026-12-13 (plan validé le 5/12 ; « on ne le fait pas en ombre, on l'applique », 6 h 26) : reprévision dès qu'une
# annonce sort. Veille Keenable par question ouverte, tri (code puis petit modèle), file registre/a-reprevoir.jsonl lue
# par le bot ; au plus 5 par jour, une par question tous les 3 jours.
COMMANDE="uv run python -u reprevision.py"
FICHIERS="registre/a-reprevoir.jsonl registre/reprevision-vus.json registre/reprevision.json"
MESSAGE="reprevision sur annonce"
DUREE_MAX="45m"
