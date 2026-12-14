# 2026-12-14 (c2-confirmation-2026.md, validé à 6 h 43) : tâche ponctuelle. Relit l'UCDP avec la priorité corrigée
# (cumul de l'année avant le fichier du mois), puis lance la partie A (un seul passage, gardes dans le script) et la
# prévision C2 pour l'Atlas. La partie A ne se lance que si la relecture a réussi.
COMMANDE="uv run python -u lecture_cartes.py && uv run python -u analyse_cartes.py && uv run --with scikit-learn==1.5.2 python -u banc_c2_2026.py && uv run --with scikit-learn==1.5.2 python -u brique_c2.py"
FICHIERS="registre/cartes registre/banc-c2-2026-a.json registre/brique-conflit-c2"
MESSAGE="relecture UCDP corrigée, confirmation de C2 (partie A) et prévision du mois suivant"
DUREE_MAX="120m"
