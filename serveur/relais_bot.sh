#!/usr/bin/env bash
# Relais du bot sur le serveur Oracle (2026-12-04 ; logique et garde-fous : relais_bot.py).
# Lancé toutes les 15 minutes (serveur/crontab). Ne fait rien tant que GitHub s'occupe des questions.
# Le bot tourne dans un arbre de travail à part (~/alphabet/bot-relais, « git worktree » du dépôt principal) avec son
# propre verrou : les collectes (verrou commun, « git reset » du dépôt principal) ne le gênent pas, et lui ne les bloque
# pas pendant ses deux heures possibles. Variable ALPHABET_RELAIS=0 (variables du dépôt, recopiées par l'installateur)
# pour couper le relais. Limite déclarée : une panne complète de GitHub (git compris) empêche aussi le relais, puisque
# le marqueur ne peut pas être publié ; le relais couvre les pannes et retards de GitHub Actions et du veilleur.
set -uo pipefail
BASE="$HOME/alphabet"; PRINCIPAL="$BASE/metac-bot-template"; ARBRE="$BASE/bot-relais"
JOURNAL="$BASE/journaux/relais_bot.log"
mkdir -p "$BASE/journaux"
export PATH="$HOME/.local/bin:$PATH"

exec 8>/tmp/alphabet-bot.lock
flock -n 8 || exit 0                       # un relais est déjà en cours

envoyer() {   # $1 : message du commit (vide : seulement renvoyer ce qui est déjà commité) ; règles de serveur/tache.sh
  if [ -n "$1" ]; then
    if git diff --cached --quiet; then return 0; fi
    git commit -q -m "registre : $1 du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
  fi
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
  cd "$ARBRE" || { echo "arbre de travail du relais introuvable ($ARBRE)"; exit 1; }
  git rebase --abort 2>/dev/null || true
  # Un enregistrement resté local après un envoi raté (prévisions déjà postées) : on le renvoie avant de repartir du dépôt.
  if git fetch -q origin main </dev/null && [ -n "$(git log --oneline origin/main..HEAD 2>/dev/null)" ]; then
    echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) renvoi d'un enregistrement resté local"; envoyer "" || exit 1
  fi
  # Relecture du 4 déc. : un « fetch » raté ne doit pas laisser tourner du code ancien.
  git fetch -q origin main </dev/null && git reset -q --hard origin/main || { echo "mise à jour du code impossible"; exit 1; }
  uv sync --locked -q </dev/null || exit 1

  MODE=$(timeout 5m uv run python relais_bot.py decider </dev/null 2>>"$JOURNAL.decisions" | tail -1)
  tail -n 2000 "$JOURNAL.decisions" > "$JOURNAL.decisions.tmp" 2>/dev/null && mv "$JOURNAL.decisions.tmp" "$JOURNAL.decisions"
  case "$MODE" in minibench|tournament|minibench!|tournament!) ;; *) exit 0 ;; esac
  INCONNU=0; case "$MODE" in *!) INCONNU=1; MODE="${MODE%!}";; esac

  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) relais du bot, mode $MODE (GitHub injoignable : $INCONNU) ; code : $(git log --oneline -1)"
  uv run python relais_bot.py marquer debut "$MODE" </dev/null
  git add -f registre/relais-bot.json
  envoyer "relais du bot : début" || exit 1      # git injoignable : pas de relais (un marqueur non publié ne protège rien)
  # Un passage GitHub lancé juste avant le marqueur ? On laisse à GitHub le temps d'apparaître, puis on revérifie.
  # Code 0 = passage GitHub en cours ou en attente → on s'efface ; 2 = GitHub injoignable → on s'efface aussi, sauf si la
  # décision venait déjà d'une attente longue avec GitHub injoignable.
  sleep 90
  uv run python relais_bot.py github </dev/null; G=$?
  if [ $G = 0 ] || { [ $G = 2 ] && [ $INCONNU = 0 ]; }; then
    echo "passage GitHub en cours ou GitHub injoignable (code $G) : le relais s'efface"
    uv run python relais_bot.py marquer fin </dev/null; git add -f registre/relais-bot.json; envoyer "relais du bot : annulé"
    exit 0
  fi
  bash serveur/lecteur.sh
  timeout -k 1m 10m uv run --with google-cloud-bigquery==3.27.0 python gdelt_bq.py --mode court </dev/null || true
  # Environnement du bot = exactement celui du pas « Prévoir » du workflow GitHub (relais_bot.environnement_du_bot).
  timeout -k 5m 120m uv run python relais_bot.py lancer "$MODE" </dev/null
  CODE=$?
  echo "bot terminé, code $CODE"
  timeout -k 1m 15m uv run --with huggingface_hub==0.26.2 python archiver_captures.py </dev/null || true
  uv run python relais_bot.py marquer fin </dev/null
  git add registre; git add -f registre/relais-bot.json
  envoyer "prévisions" || CODE=1
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) fin du relais (code $CODE)"
  exit $CODE
) >> "$JOURNAL" 2>&1
CODE=$?
tail -n 3000 "$JOURNAL" > "$JOURNAL.tmp" && mv "$JOURNAL.tmp" "$JOURNAL"
exit $CODE
