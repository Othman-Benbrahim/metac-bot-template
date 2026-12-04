# 2026-12-04 (décision de l'auteur) : nettoyage mensuel de ce qui se reconstruit tout seul (caches de uv et de pip,
# compactage git, paquets apt téléchargés, journaux système au-delà de 200 Mo). Rien de ce qui ne se reconstruit pas.
COMMANDE="flock -n /tmp/alphabet-bot.lock uv cache prune -q || true; pip cache purge -q 2>/dev/null || true; git gc --auto -q || true; sudo -n apt-get -qq clean || true; sudo -n journalctl -q --vacuum-size=200M || true; uv run python serveur/disque.py"
FICHIERS="registre/serveur-disque.json"
MESSAGE="nettoyage du serveur"
DUREE_MAX="30m"
