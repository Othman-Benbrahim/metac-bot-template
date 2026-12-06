# 2026-12-06 : registre des moments de décision (moments.py) recalculé chaque soir après le calendrier du Conseil.
# Transférée depuis .github/workflows/collecte_rss.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_consilium.py || true; uv run python collecte_eurostat_calendrier.py || true; uv run python moments.py || true; uv run python collecte_rss.py || e=1; exit \$e"
FICHIERS="registre/anticipation registre/calendrier-consilium.csv registre/moments.csv registre/calendrier-eurostat.csv registre/puits registre/rss-accord.csv registre/rss-comptes.csv registre/rss-familles-vus.txt registre/rss-familles.csv registre/rss-matieres.csv registre/rss-regions.csv registre/rss-sante.csv registre/rss-titres.csv registre/rss-trois-codeurs.csv registre/rss-vus.txt"
MESSAGE="rss"
DUREE_MAX="20m"
