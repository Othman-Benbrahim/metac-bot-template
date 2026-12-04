# 2026-12-05 (décision de l'auteur, après la perte de la recherche gelée des bancs, effacée par GitHub au bout de 7 jours
# sans usage) : troisième copie, sur le disque du serveur (hors dépôt git, comprise dans les sauvegardes du disque
# Oracle), des recherches archivées dans le dépôt Hugging Face privé : recherche gelée des bancs (jugement) et
# recherches capturées en direct (tournoi). Seuls les fichiers nouveaux sont téléchargés. Chaque nuit.
COMMANDE="e=0; for s in jugement:jugement recherches:tournoi; do uv run --with huggingface_hub==0.26.2 python archiver_captures.py --dossier \$HOME/alphabet/recherches/\${s#*:} --sous-dossier \${s%%:*} --restaurer || e=1; done; exit \$e"
FICHIERS=""
MESSAGE="copie des recherches archivées"
DUREE_MAX="60m"
