# Transférée depuis .github/workflows/collecte_cadrage.yaml (2026-12-04) : environnement EmoAtlas à part, créé une fois
# dans ~/alphabet/emo (au lieu de /tmp à chaque passage).
COMMANDE="E=\$HOME/alphabet/emo; if [ ! -x \$E/bin/python ]; then uv venv -q --python 3.11 \$E && uv pip install -q --python \$E/bin/python 'numpy<2' emoatlas httpx 'en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.7.1/en_core_web_sm-3.7.1-py3-none-any.whl'; fi; \$E/bin/python collecte_cadrage.py"
FICHIERS="registre/cadrage.csv registre/cadrage-vus.txt"
MESSAGE="cadrage des acteurs"
DUREE_MAX="45m"
