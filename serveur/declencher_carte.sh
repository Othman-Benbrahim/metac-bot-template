#!/usr/bin/env bash
# 2026-12-10 (accord de l'auteur, 12 h 12) : le serveur lance le workflow « carte » de lecteur-local (page des briefs,
# carte, entités) à heure fixe, au lieu de l'horaire de GitHub qui dérive de plusieurs heures. Clé limitée à
# lecteur-local, permission Actions seulement (secret LECTEUR_JETON_ACTIONS, jamais affichée). Journal : code HTTP seul.
source "$HOME/alphabet/secrets/env" 2>/dev/null
J="$HOME/alphabet/journaux/declencher_carte.log"
if [ -z "${LECTEUR_JETON_ACTIONS:-}" ]; then echo "$(date -u +%FT%TZ) clé absente" >> "$J"; exit 0; fi
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
  -H "Accept: application/vnd.github+json" -H "Authorization: Bearer $LECTEUR_JETON_ACTIONS" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/Othman-Benbrahim/lecteur-local/actions/workflows/carte.yaml/dispatches \
  -d '{"ref":"main"}')
echo "$(date -u +%FT%TZ) carte : HTTP $code (204 = lancé)" >> "$J"
