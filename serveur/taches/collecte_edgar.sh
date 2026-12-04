# Transférée depuis .github/workflows/collecte_edgar.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_edgar.py && uv run python mise_au_point/resultats_entreprises_v2_essai.py || e=1; exit \$e"
FICHIERS="registre/edgar-trimestres.csv registre/mise-au-point/resultats-entreprises-v2.json registre/mise-au-point/resultats-entreprises.json"
MESSAGE="edgar"
DUREE_MAX="20m"
