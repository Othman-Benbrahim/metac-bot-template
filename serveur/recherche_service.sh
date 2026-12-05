#!/usr/bin/env bash
# 2026-12-05 (décision de l'auteur) : garde le service de recherche (serveur/recherche_api.py) en marche, sur
# 127.0.0.1 seulement. Lancé toutes les 5 minutes par la crontab : démarre le service s'il est arrêté, le relance si
# son code a changé dans le dépôt. Ne touche pas au dépôt (les tâches le mettent à jour).
set -u
export PATH="$HOME/.local/bin:$PATH"
BASE="$HOME/alphabet"
DEPOT="$BASE/metac-bot-template"
ETAT="$BASE/recherche"
PIDF="$ETAT/service.pid"
VERF="$ETAT/service.version"
mkdir -p "$ETAT"
cd "$DEPOT" || exit 1
VERSION=$(git log -1 --format=%H -- serveur/recherche_api.py recherche_index.py 2>/dev/null)
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  [ "$(cat "$VERF" 2>/dev/null)" = "$VERSION" ] && exit 0
  kill "$(cat "$PIDF")" 2>/dev/null; sleep 2
fi
# shellcheck disable=SC1091
source "$BASE/secrets/env"
[ -n "${RECHERCHE_CLE:-}" ] || { echo "$(date -u +%FT%TZ) RECHERCHE_CLE absente : service non démarré" >> "$ETAT/service.log"; exit 0; }
setsid nohup uv run python -u serveur/recherche_api.py >> "$ETAT/service.log" 2>&1 < /dev/null &
echo $! > "$PIDF"
echo "$VERSION" > "$VERF"
echo "$(date -u +%FT%TZ) service démarré (pid $!, code ${VERSION:0:7})" >> "$ETAT/service.log"
