# Transférée depuis .github/workflows/collecte_owid.yaml : OWID, réunions eurodéputés (Integrity Watch EU),
# taux directeurs (BIS), élections à venir (IFES), procès (Just Security). Chaque étape tourne même si une autre échoue.
COMMANDE="e=0; for s in collecte_owid collecte_lobbying collecte_bis collecte_elections_ifes collecte_justsecurity; do uv run python -u \$s.py || e=1; done; exit \$e"
FICHIERS="registre/owid registre/lobbying registre/bis registre/elections-ifes registre/justsecurity"
MESSAGE="OWID"
DUREE_MAX="120m"
