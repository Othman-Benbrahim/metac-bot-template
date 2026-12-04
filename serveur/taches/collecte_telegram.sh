# Transférée depuis .github/workflows/collecte_telegram.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python collecte_telegram.py || e=1; exit \$e"
FICHIERS="registre/telegram-chaines.csv registre/telegram-liste-journal.csv registre/telegram-messages.csv registre/telegram-releves.csv"
MESSAGE="telegram"
DUREE_MAX="40m"
