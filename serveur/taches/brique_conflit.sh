# 2026-12-09 : la brique de conflit (prévision prospective, hypothesis « brique-conflit-prospective ») était lancée sur
# GitHub par workflow_run après « Lecture des cartes publiées » ; depuis le transfert de la lecture des cartes sur le
# serveur (4 déc.), plus rien ne la lançait (passage du 7 déc. manqué). Lancée désormais après lecture_cartes (même
# tâche serveur), et lançable seule pour rattraper. Mêmes étapes que .github/workflows/brique_conflit.yaml.
COMMANDE="e=0; if [ ! -e registre/brique-conflit/modele.json ]; then uv run --with scikit-learn==1.5.2 python -u brique_conflit.py entrainer || e=1; fi; uv run python -u brique_conflit.py prevoir || e=1; uv run python -u brique_conflit.py noter || e=1; exit \$e"
FICHIERS="registre/brique-conflit"
MESSAGE="brique de conflit"
DUREE_MAX="30m"
