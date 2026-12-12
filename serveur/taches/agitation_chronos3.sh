# 2026-12-11 (essai chronos3-agitation, bras « seul » ; accord de l'auteur à 21 h 58, exception pour le poids de PyTorch) :
# table quotidienne de l'agitation par Chronos-3 pour la brique des prix (NASDAQ, bitcoin, éther), après les cours FRED.
# Environnement onnxruntime + numpy (sans PyTorch, 23 h 17), installé une fois par la tâche chronos3_installer.
COMMANDE="PYTHONPATH=. $HOME/venv-chronos3-onnx/bin/python -u agitation_chronos3.py"
FICHIERS="registre/agitation-chronos3.json"
MESSAGE="agitation Chronos-3"
DUREE_MAX="30m"
