# 2026-12-06 (plan validé par l'auteur, 8 h 28 ; IA le 6/12 à 9 h 53) : chaque jour, 10 questions du bot (rotation) ; une IA
# (Azure, puis OVH, puis Gemini selon les clés) propose et juge des sources, Keenable complète ; méthode mécanique en secours.
# 2026-12-13 : plus 3 angles morts des questions possibles par le modèle LOCAL du serveur (tout local).
COMMANDE="uv run python -u decouverte_sources.py"
FICHIERS=""
MESSAGE="découverte de sources"
DUREE_MAX="60m"
