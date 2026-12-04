#!/usr/bin/env bash
# Met le code à jour depuis le dépôt et installe serveur/crontab comme planification de l'utilisateur ubuntu.
# Sans risque à relancer. Lancé une fois par le workflow « Serveur Oracle : planifier », puis chaque heure par cron.
set -euo pipefail
DEPOT="$HOME/alphabet/metac-bot-template"
exec 9>/tmp/alphabet-registre.lock
flock 9   # ne pas changer le code sous les pieds d'une tâche en cours
cd "$DEPOT"
git rebase --abort 2>/dev/null || true          # 2026-12-04 : état laissé par un envoi raté
git fetch -q origin main </dev/null && git reset -q --hard origin/main
exec 9>&-
if [ "$(timedatectl show -p Timezone --value 2>/dev/null)" != "Etc/UTC" ] && [ "$(timedatectl show -p Timezone --value 2>/dev/null)" != "UTC" ]; then
  sudo -n timedatectl set-timezone Etc/UTC || true
fi
crontab serveur/crontab
echo "code : $(git log --oneline -1)"
echo "fuseau : $(timedatectl show -p Timezone --value)"
echo "== planification installée :"
crontab -l | grep -vE '^\s*(#|$)' | grep -v '^SHELL=\|^PATH='
