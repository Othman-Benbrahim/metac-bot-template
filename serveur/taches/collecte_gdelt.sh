# Transférée depuis .github/workflows/collecte_gdelt.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_gdelt.py || e=1; exit \$e"
FICHIERS="registre/gdelt-chine-jours.txt registre/gdelt-chine-sanctions.csv registre/gdelt-hostilites-jours.txt registre/gdelt-hostilites-ru.csv registre/gdelt-jours.txt registre/gdelt-manifestations.csv registre/gdelt-paires-jour.csv registre/gdelt-paires-jours.txt registre/gdelt-paires-mois.csv"
MESSAGE="gdelt"
DUREE_MAX="150m"
