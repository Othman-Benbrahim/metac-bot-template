#!/usr/bin/env bash
# Relais du bot sur le serveur Oracle (2026-12-04 ; logique et garde-fous : relais_bot.py).
# Lancé toutes les 15 minutes (serveur/crontab). Ne fait rien tant que GitHub s'occupe des questions.
# Le bot tourne dans un arbre de travail à part (~/alphabet/bot-relais, « git worktree » du dépôt principal) avec son
# propre verrou : les collectes (verrou commun, « git reset » du dépôt principal) ne le gênent pas, et lui ne les bloque
# pas pendant ses deux heures possibles. Variable ALPHABET_RELAIS=0 (variables du dépôt, recopiées par l'installateur)
# pour couper le relais.
set -uo pipefail
BASE="$HOME/alphabet"; PRINCIPAL="$BASE/metac-bot-template"; ARBRE="$BASE/bot-relais"
JOURNAL="$BASE/journaux/relais_bot.log"
mkdir -p "$BASE/journaux"
export PATH="$HOME/.local/bin:$PATH"

exec 8>/tmp/alphabet-bot.lock
flock -n 8 || exit 0                       # un relais est déjà en cours

envoyer() {   # $1 : message du commit ; mêmes règles que serveur/tache.sh
  if git diff --cached --quiet; then return 0; fi
  git commit -q -m "registre : $1 du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
  for essai in 1 2 3 4 5; do
    if git pull -q --rebase -X theirs origin main </dev/null && git push -q origin HEAD:main </dev/null; then
      echo "enregistré : $(git log --oneline -1)"; return 0
    fi
    git rebase --abort 2>/dev/null || true
    sleep $((essai * 10))
  done
  echo "ÉCHEC de l'envoi au dépôt"; return 1
}

(
  # shellcheck disable=SC1091
  source "$BASE/secrets/env"
  [ "${ALPHABET_RELAIS:-1}" = "0" ] && exit 0
  if [ ! -e "$ARBRE/.git" ]; then
    git -C "$PRINCIPAL" fetch -q origin main </dev/null
    git -C "$PRINCIPAL" worktree add -q --detach "$ARBRE" origin/main </dev/null || exit 1
  fi
  cd "$ARBRE" || exit 1
  git rebase --abort 2>/dev/null || true
  git fetch -q origin main </dev/null && git reset -q --hard origin/main
  uv sync --locked -q </dev/null || exit 1
  # Mêmes correspondances de noms que le workflow du bot (run_alphabet_bot.yaml)
  export OPENAI_API_KEY="${FANTASY_API_KEY:-${OPENAI_API_KEY:-}}" NVIDIA_NIM_API_KEY="${NVIDIA_API_KEY:-}" \
         AWS_REGION_NAME="${AWS_REGION_NAME:-us-east-1}" OPENAI_API_BASE="${ALPHABET_API_BASE:-}" \
         ALPHABET_TRADUCTION="${ALPHABET_TRADUCTION:-1}" ALPHABET_PRESELECTION="${ALPHABET_PRESELECTION:-1}" \
         ALPHABET_INVARIANCE_TAUX="${ALPHABET_INVARIANCE_TAUX:-0.2}" ALPHABET_NEGATION_TAUX="${ALPHABET_NEGATION_TAUX:-0.2}" \
         ALPHABET_FIDELITE="${ALPHABET_FIDELITE:-1}" ALPHABET_MAX_QUESTIONS="${ALPHABET_MAX_QUESTIONS:-0}" ALPHABET_REPREVOIR="" \
         FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"

  MODE=$(timeout 5m uv run python relais_bot.py decider </dev/null 2>>"$JOURNAL.decisions" | tail -1)
  tail -n 2000 "$JOURNAL.decisions" > "$JOURNAL.decisions.tmp" 2>/dev/null && mv "$JOURNAL.decisions.tmp" "$JOURNAL.decisions"
  case "$MODE" in minibench|tournament) ;; *) exit 0 ;; esac

  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) relais du bot, mode $MODE ; code : $(git log --oneline -1)"
  uv run python relais_bot.py marquer debut "$MODE" </dev/null
  git add -f registre/relais-bot.json
  envoyer "relais du bot : début" || exit 1
  # Un passage GitHub lancé juste avant le marqueur ? On laisse à GitHub le temps d'apparaître, puis on revérifie.
  sleep 90
  if uv run python relais_bot.py github </dev/null; then
    echo "un passage GitHub du bot est apparu : le relais s'efface"
    uv run python relais_bot.py marquer fin </dev/null; git add -f registre/relais-bot.json; envoyer "relais du bot : annulé"
    exit 0
  fi
  bash serveur/lecteur.sh
  timeout 10m uv run --with google-cloud-bigquery==3.27.0 python gdelt_bq.py --mode court </dev/null || true
  timeout 120m uv run python alphabet_bot.py --mode "$MODE" </dev/null
  CODE=$?
  echo "bot terminé, code $CODE"
  uv run --with huggingface_hub==0.26.2 python archiver_captures.py </dev/null || true
  uv run python relais_bot.py marquer fin </dev/null
  git add registre; git add -f registre/relais-bot.json
  envoyer "prévisions" || CODE=1
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) fin du relais (code $CODE)"
  exit $CODE
) >> "$JOURNAL" 2>&1
CODE=$?
tail -n 3000 "$JOURNAL" > "$JOURNAL.tmp" && mv "$JOURNAL.tmp" "$JOURNAL"
exit $CODE
