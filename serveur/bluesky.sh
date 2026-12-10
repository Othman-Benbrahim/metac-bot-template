#!/usr/bin/env bash
# 2026-12-10 : veille Bluesky HORS du verrou commun des tâches (son propre verrou), toutes les 3 heures. Le rattrapage
# (≈ 460 messages par seconde) prend environ 16 minutes pour 3 heures de flux ; le tenir sous le verrou commun aurait
# retardé les autres tâches. Les fichiers publics vont dans ~/alphabet/bluesky/public ; la tâche courte
# « collecte_bluesky » les recopie dans registre/ et les publie. Journal : ~/alphabet/journaux/bluesky.log.
set -uo pipefail
BASE="$HOME/alphabet"; DEPOT="$BASE/metac-bot-template"; PUB="$BASE/bluesky/public"
J="$BASE/journaux/bluesky.log"
export PATH="$HOME/.local/bin:$PATH" BLUESKY_PUBLIC="$PUB"
mkdir -p "$PUB/bluesky" "$BASE/journaux"
exec 7>/tmp/alphabet-bluesky.lock
flock -n 7 || exit 0
cd "$DEPOT" || exit 1
# premier passage hors verrou : on reprend ce qui a déjà été publié
for f in bluesky-comptes.csv bluesky-releves.csv; do [ -f "$PUB/$f" ] || cp -a "registre/$f" "$PUB/" 2>/dev/null; done
[ -n "$(ls -A "$PUB/bluesky" 2>/dev/null)" ] || cp -a registre/bluesky/. "$PUB/bluesky/" 2>/dev/null
echo "=== $(date -u +%FT%TZ) début" >> "$J"
timeout 50m uv run --with websockets==13.1 python -u collecte_bluesky.py >> "$J" 2>&1
echo "=== $(date -u +%FT%TZ) fin (code $?)" >> "$J"
tail -n 3000 "$J" > "$J.tmp" && mv "$J.tmp" "$J"
