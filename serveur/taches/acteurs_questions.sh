# 2026-12-05 (décision de l'auteur) : brique 1 du plan « reprévoir dès qu'une annonce sort » ; qui tranchera chaque
# question ouverte, noté une fois par question (petit modèle, relais et plafonds des briefs). Chaque jour.
COMMANDE="uv run python -u acteurs_questions.py"
FICHIERS="registre/questions-acteurs.jsonl registre/mistral-depense.jsonl"
MESSAGE="acteurs des questions ouvertes"
DUREE_MAX="20m"
