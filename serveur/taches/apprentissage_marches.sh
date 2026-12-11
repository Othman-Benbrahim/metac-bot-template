# 2026-12-11 (demande de l'auteur, 13 h 54 ; plan validé à 14 h 01) : modèle d'évaluation qui apprend — prévisions du
# jour scellées pour la brique en service et ses challengers, réglages réappris chaque mois, notation des questions échues.
# Voir apprentissage_marches.py. Après la collecte FRED (23 h 17 UTC).
COMMANDE="uv run python -u apprentissage_marches.py"
FICHIERS="registre/apprentissage/previsions.jsonl registre/apprentissage/previsions-retro.jsonl.gz registre/apprentissage/reglages.json registre/apprentissage/scores.json"
MESSAGE="apprentissage des marches"
DUREE_MAX="30m"
