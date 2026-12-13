# 2026-12-13 (accord de l'auteur, 6 h 52) : mesure préenregistrée « familles sans étapes programmées »
# (preenregistrements/familles-sans-etapes.md). 25 questions ForecastBench par groupe, bras M contre p_S, plafond 3 $.
COMMANDE="uv run python -u banc_familles_etapes.py --n 25 --budget 3"
FICHIERS="registre/banc-familles-etapes.jsonl registre/banc-familles-etapes.json"
MESSAGE="mesure familles sans etapes"
DUREE_MAX="180m"
