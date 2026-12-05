# Contrôle de santé des collectes (2026-12-04) : fichiers présents, non vides, à jour selon leur rythme.
# 2026-12-05 : puis suivi valide à tout moment des prévisions publiées (suivi_sequentiel.py, page Metaculus).
COMMANDE="e=0; uv run python -u sante_collectes.py || e=1; uv run python -u suivi_sequentiel.py || e=1; exit \$e"
FICHIERS="registre/sante-collectes.json registre/suivi-sequentiel.json"
MESSAGE="santé des collectes"
DUREE_MAX="10m"
