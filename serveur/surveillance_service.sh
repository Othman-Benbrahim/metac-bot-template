#!/usr/bin/env bash
# 2026-12-07 (accord de l'auteur, « On l'installe sur Oracle ») : garde changedetection.io en marche, sur 127.0.0.1:5000
# seulement (jamais dans le tunnel). Lancé toutes les 5 minutes par la crontab : la première fois, installe l'outil dans
# son propre environnement (~/alphabet/changedetection/env, version fixée) ; ensuite, le démarre s'il est arrêté.
# Les pages surveillées sont choisies par surveillance_pages.py (tâche « surveillance_pages »).
set -u
export PATH="$HOME/.local/bin:$PATH"
VERSION_CD="0.71.1"
BASE="${ALPHABET_BASE:-$HOME/alphabet}"
ICI="$BASE/changedetection"
ENV="$ICI/env"
DONNEES="$ICI/donnees"
PIDF="$ICI/service.pid"
LOG="$ICI/service.log"
PORT="${CHANGEDETECTION_PORT:-5000}"
mkdir -p "$ICI"
exec 8>"$ICI/service.lock"
flock -n 8 || exit 0            # une installation en cours : ne rien faire
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  exit 0
fi
if [ "$("$ENV/bin/python" -c 'import changedetectionio; print(changedetectionio.__version__)' 2>/dev/null)" != "$VERSION_CD" ]; then
  echo "$(date -u +%FT%TZ) installation de changedetection.io $VERSION_CD" >> "$LOG"
  rm -rf "$ENV"
  # pip (installation officielle de l'outil) : uv refuse une dépendance publiée en préversion (pyppeteer-ng)
  uv venv -q --seed --python ">=3.11" "$ENV" >> "$LOG" 2>&1 \
    && "$ENV/bin/pip" install -q "changedetection.io==$VERSION_CD" >> "$LOG" 2>&1 \
    || { echo "$(date -u +%FT%TZ) ÉCHEC de l'installation" >> "$LOG"; exit 1; }
fi
mkdir -p "$DONNEES"
# -h 127.0.0.1 : écoute locale seulement ; LOGGER_LEVEL WARNING pour garder un journal court
setsid nohup "$ENV/bin/changedetection.io" -h 127.0.0.1 -p "$PORT" -d "$DONNEES" -C -l WARNING >> "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
echo "$(date -u +%FT%TZ) changedetection.io démarré (pid $!, port $PORT)" >> "$LOG"
tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
