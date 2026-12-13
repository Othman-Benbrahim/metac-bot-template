#!/usr/bin/env bash
# Lance UNE tâche transférée sur le serveur Oracle, comme le ferait son workflow GitHub :
#   mise à jour du code depuis le dépôt → dépendances → clés → commande → enregistrement dans le dépôt.
# Usage : serveur/tache.sh <nom>   ; la tâche est décrite dans serveur/taches/<nom>.sh
#   (COMMANDE, FICHIERS à enregistrer, MESSAGE du commit, DUREE_MAX facultative).
# Journal : ~/alphabet/journaux/<nom>.log (gardé à 3000 lignes). Un verrou évite que deux tâches
# écrivent dans le dépôt en même temps (équivalent du « concurrency » des workflows).
set -uo pipefail
NOM="${1:?nom de tâche manquant}"
BASE="$HOME/alphabet"; DEPOT="$BASE/metac-bot-template"; JOURNAUX="$BASE/journaux"
JOURNAL="$JOURNAUX/$NOM.log"
mkdir -p "$JOURNAUX"
export PATH="$HOME/.local/bin:$PATH"

exec 9>/tmp/alphabet-registre.lock
flock 9

(
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) début de $NOM"
  cd "$DEPOT" || exit 1
  # 2026-12-04 : un envoi raté peut laisser un « rebase » en cours ; on le défait avant de repartir du dépôt
  git rebase --abort 2>/dev/null || true
  git fetch -q origin main && git reset -q --hard origin/main
  echo "code : $(git log --oneline -1)"
  DEF="serveur/taches/$NOM.sh"
  [ -f "$DEF" ] || { echo "tâche inconnue : $DEF"; exit 1; }
  COMMANDE=""; FICHIERS=""; MESSAGE="$NOM"; DUREE_MAX="90m"
  # shellcheck disable=SC1090
  source "$DEF"
  uv sync --locked -q
  # shellcheck disable=SC1091
  source "$BASE/secrets/env"
  timeout "$DUREE_MAX" bash -c "$COMMANDE" </dev/null
  CODE=$?
  echo "commande terminée, code $CODE"
  for f in $FICHIERS; do [ -e "$f" ] && git add -f "$f"; done
  if git diff --cached --quiet; then
    echo "rien de nouveau à enregistrer"
  else
    git commit -q -m "registre : $MESSAGE du $(date -u +%Y-%m-%dT%H:%MZ) (serveur)"
    # 2026-12-13 : un fichier suivi modifié hors FICHIERS bloquait le « pull --rebase » (collecte_rss, 10-13/12) ; on le
    # signale et on le remet comme au dépôt (de toute façon, la tâche suivante repart de origin/main)
    RESTE=$(git diff --name-only)
    # code 3 = envoyé, mais des fichiers ont été oubliés : la panne reste visible sans rebloquer l'envoi (relecture du 13/12)
    HORS=0
    [ -n "$RESTE" ] && { echo "HORS_FICHIERS (non enregistrés) : $(echo $RESTE | tr '\n' ' ')"; git checkout -q -- .; HORS=1; }
    ENVOYE=0
    for essai in 1 2 3; do
      # 2026-12-04 (briefs : conflit sur registre/bigquery-compteur.json, écrit aussi par le bot sur GitHub) : en cas de
      # conflit sur un même fichier, la version de CETTE tâche l'emporte (-X theirs, sens du rebase) ; sinon on défait
      # le rebase avant de réessayer
      if git pull -q --rebase -X theirs origin main </dev/null && git push -q origin HEAD:main </dev/null; then ENVOYE=1; break; fi
      git rebase --abort 2>/dev/null || true
      sleep 20
    done
    [ $ENVOYE = 1 ] && echo "enregistré : $(git log --oneline -1)" || { echo "ÉCHEC de l'envoi au dépôt"; CODE=1; }
    [ $HORS = 1 ] && [ $CODE = 0 ] && CODE=3
  fi
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) fin de $NOM (code $CODE)"
  exit $CODE
) >> "$JOURNAL" 2>&1
CODE=$?
tail -n 3000 "$JOURNAL" > "$JOURNAL.tmp" && mv "$JOURNAL.tmp" "$JOURNAL"
exit $CODE
