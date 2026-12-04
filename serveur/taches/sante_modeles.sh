# Transférée depuis .github/workflows/sante_modeles.yaml (2026-12-04) : sonde des modèles toutes les 3 heures.
# Mêmes correspondances de noms que le workflow (clé Fantasy prioritaire, NVIDIA, Bedrock, variables ALPHABET_*).
COMMANDE="export OPENAI_API_KEY=\"\${FANTASY_API_KEY:-\${OPENAI_API_KEY:-}}\" NVIDIA_NIM_API_KEY=\"\${NVIDIA_API_KEY:-}\" AWS_REGION_NAME=\"\${AWS_REGION_NAME:-us-east-1}\" OPENAI_API_BASE=\"\${ALPHABET_API_BASE:-}\"; uv run python sante_modeles.py"
FICHIERS="registre/sante-modeles.jsonl registre/mistral-depense.jsonl"
MESSAGE="santé des modèles"
DUREE_MAX="20m"
