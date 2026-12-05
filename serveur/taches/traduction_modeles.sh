# 2026-12-05 (décision de l'auteur, 20 h 17) : installe une fois le traducteur local (allemand, russe, ukrainien vers le
# français, modèles OPUS-MT convertis pour CTranslate2). Ne fait rien si les trois modèles sont déjà là.
COMMANDE="uv run --with ctranslate2==4.6.0 --with sentencepiece==0.2.0 --with transformers==4.46.3 --with torch==2.5.1 python -u traduction_locale.py --installer"
FICHIERS=""
MESSAGE="installation du traducteur local"
DUREE_MAX="40m"
