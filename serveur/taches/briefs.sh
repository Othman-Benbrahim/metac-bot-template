# Transférée depuis .github/workflows/briefs.yaml (2026-12-04, orchestration). Briefs (modèles : mêmes clés), puis
# signaux sans effet sur les prévisions. Chaque étape tourne même si la précédente échoue (comme « if: always() »).
COMMANDE="bash serveur/lecteur.sh; e=0; uv run python -u brief.py --max 16 --file-telephone 30 || e=1; uv run python -u briefs_questions.py || true; uv run python -u recoupement_briefs.py || true; uv run --with google-cloud-bigquery==3.27.0 python -u treves.py || true; uv run python -u couches.py || true; exit \$e"
FICHIERS="briefs registre/briefs-questions.json registre/briefs-recoupement.json registre/briefs-recoupement-inventaire.json registre/couche-invisible.json registre/signaux-faibles.jsonl registre/classement-ombre.jsonl registre/treves-alertes.json registre/treves-journal.jsonl registre/bigquery-compteur.json registre/mistral-depense.jsonl"
MESSAGE="briefs"
DUREE_MAX="60m"
