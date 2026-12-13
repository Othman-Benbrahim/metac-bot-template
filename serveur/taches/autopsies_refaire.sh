# 2026-12-12 (demande de l'auteur, 17 h 25) : refaire l'autopsie de Palisades (47010) et de la Fed (47026) avec les
# nouvelles causes de dysfonctionnement ; la page lit la dernière autopsie de chaque question.
COMMANDE="uv run python -u autopsie.py --refaire 46821,46852,46868"
FICHIERS="registre/autopsies.jsonl registre/autopsies-bilan.json"
MESSAGE="autopsies « malchance » d avant la règle refaites (Zelensky, MSTR, Ir-192)"
DUREE_MAX="20m"
