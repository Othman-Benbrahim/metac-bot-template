# 2026-12-04 (décision de l'auteur, exception documentée) : brouillage GPS quotidien d'après gpsjam.org, par pays et
# par zone (collecte_brouillage_gps.py). Reprise de l'historique depuis 2022, 60 jours par passage.
COMMANDE="uv run --with h3==4.1.2 python -u collecte_brouillage_gps.py"
FICHIERS="registre/brouillage-gps.csv registre/brouillage-gps-jours.txt"
MESSAGE="brouillage GPS (gpsjam.org)"
DUREE_MAX="20m"
