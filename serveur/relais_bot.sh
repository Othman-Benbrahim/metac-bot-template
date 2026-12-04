#!/usr/bin/env bash
# Relais du bot sur le serveur Oracle (2026-12-04 ; logique et garde-fous : relais_bot.py).
# Lancé toutes les 15 minutes (serveur/crontab). Ne fait rien tant que GitHub s'occupe des questions.
#
# Deux arbres de travail à part (« git worktree » du dépôt principal), avec leur propre verrou :
#   ~/alphabet/bot-relais           : le bot et ses enregistrements ;
#   ~/alphabet/bot-relais-marqueur  : uniquement le marqueur registre/relais-bot.json (publication, battement de cœur
#                                     toutes les 5 minutes pendant le bot, clôture) — jamais gêné par les fichiers que
#                                     le bot est en train d'écrire.
# Les collectes (verrou commun, « git reset » du dépôt principal) ne gênent pas le relais, et il ne les bloque pas.
#
# Le marqueur vaut 30 minutes depuis son dernier battement (relais_bot.VALIDITE). Si le battement ne peut plus être
# publié pendant 15 minutes, le bot du serveur est ARRÊTÉ avant que le marqueur n'expire (sinon GitHub pourrait
# reprendre pendant qu'il tourne encore). Serveur éteint en plein relais : le marqueur expire en 30 minutes au plus.
#
# Couper le relais : variable du dépôt ALPHABET_RELAIS=0 (recopiée sur le serveur toutes les 3 heures), ou, tout de
# suite, un fichier serveur/relais-coupe dans le dépôt. Limite déclarée : si GitHub ne répond pas (API ou git), pas de
# relais (le marqueur ne pourrait pas protéger) ; le relais couvre les cas où GitHub répond mais n'a pas lancé le bot.
set -uo pipefail
BASE="$HOME/alphabet"; PRINCIPAL="$BASE/metac-bot-template"
ARBRE="$BASE/bot-relais"; MARQ="$BASE/bot-relais-marqueur"
JOURNAL="$BASE/journaux/relais_bot.log"; DERNIER="$BASE/relais-dernier"; RENVOIS="$BASE/relais-renvois"
mkdir -p "$BASE/journaux"
export PATH="$HOME/.local/bin:$PATH"

exec 8>/tmp/alphabet-bot.lock
flock -n 8 || exit 0                       # un relais est déjà en cours

pousser() {   # dans le dossier courant : pull --rebase puis push, ${ESSAIS:-5} essais (règles de serveur/tache.sh)
  for essai in $(seq "${ESSAIS:-5}"); do
    if timeout 2m git pull -q --rebase -X theirs origin main </dev/null && timeout 2m git push -q origin HEAD:main </dev/null; then
      echo "enregistré : $(git log --oneline -1)"; return 0
    fi
    git rebase --abort 2>/dev/null || true
    sleep $((essai * 10))
  done
  echo "ÉCHEC de l'envoi au dépôt"; return 1
}

arbre() {     # $1 : dossier ; crée l'arbre de travail détaché s'il manque
  if [ ! -e "$1/.git" ]; then
    git -C "$PRINCIPAL" worktree prune </dev/null 2>/dev/null || true
    git -C "$PRINCIPAL" worktree add -q --detach "$1" origin/main </dev/null || return 1
  fi
}

marqueur() {  # $1 : debut | vu | fin ; $2 : mode ; publie le marqueur depuis l'arbre du marqueur. Échec → code 1.
  ( cd "$MARQ" || exit 1
    git rebase --abort 2>/dev/null || true
    timeout 2m git fetch -q origin main </dev/null && git reset -q --hard origin/main || exit 1
    python3 relais_bot.py marquer "$1" "${2:-}" >/dev/null || exit 1
    git add -f registre/relais-bot.json
    git diff --cached --quiet && { echo "marqueur inchangé ($1)"; exit 1; }
    git commit -q -m "registre : relais du bot : $1 du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
    pousser )
}

(
  # shellcheck disable=SC1091
  source "$BASE/secrets/env"
  timeout 2m git -C "$PRINCIPAL" fetch -q origin main </dev/null || { echo "dépôt injoignable : rien ce tour-ci"; exit 1; }
  arbre "$MARQ" || exit 1
  arbre "$ARBRE" || exit 1

  # 1. Verrou obtenu : aucun relais ne tourne ici. Un marqueur encore actif sur main est donc orphelin (serveur
  #    redémarré, envoi raté) : on le clôt AVANT tout le reste (interrupteurs compris), pour rendre la main à GitHub.
  ( cd "$MARQ" && timeout 2m git fetch -q origin main </dev/null && git reset -q --hard origin/main \
    && python3 relais_bot.py actif >/dev/null ) && { echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) marqueur orphelin clos"; marqueur fin; }

  # 2. Interrupteurs
  [ "${ALPHABET_RELAIS:-1}" = "0" ] && exit 0
  [ -e "$MARQ/serveur/relais-coupe" ] && exit 0

  cd "$ARBRE" || exit 1
  git rebase --abort 2>/dev/null || true
  # 3. Un enregistrement resté local après un envoi raté (prévisions déjà postées) : on le renvoie ; après 4 échecs de
  #    suite, il est abandonné (signalé dans le journal) pour ne pas bloquer le relais indéfiniment.
  if [ -n "$(git log --oneline origin/main..HEAD 2>/dev/null)" ]; then
    echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) renvoi d'un enregistrement resté local"
    if pousser; then rm -f "$RENVOIS"
    else
      n=$(( $(cat "$RENVOIS" 2>/dev/null || echo 0) + 1 )); echo $n > "$RENVOIS"
      [ $n -lt 4 ] && exit 1
      echo "ABANDON de l'enregistrement local après 4 échecs : $(git log --oneline origin/main..HEAD | tr '\n' ' ')"; rm -f "$RENVOIS"
    fi
  fi
  timeout 2m git fetch -q origin main </dev/null && git reset -q --hard origin/main || { echo "mise à jour du code impossible"; exit 1; }
  uv sync --locked -q </dev/null || exit 1
  export LITELLM_LOCAL_MODEL_COST_MAP=True

  # 4. Pas deux relais à moins d'une heure d'intervalle (si le bot du serveur n'a pas pu prévoir, GitHub reprend la main).
  if [ -f "$DERNIER" ] && [ $(( $(date +%s) - $(cat "$DERNIER" 2>/dev/null || echo 0) )) -lt 3600 ]; then exit 0; fi
  # 5. Horloge synchronisée exigée (le marqueur est daté par le serveur et lu par GitHub).
  [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = "yes" ] || { echo "horloge non synchronisée : pas de relais"; exit 1; }

  MODE=$(timeout 5m uv run python relais_bot.py decider </dev/null 2>>"$JOURNAL.decisions" | tail -1)
  tail -n 2000 "$JOURNAL.decisions" > "$JOURNAL.decisions.tmp" 2>/dev/null && mv "$JOURNAL.decisions.tmp" "$JOURNAL.decisions"
  case "$MODE" in minibench|tournament) ;; *) exit 0 ;; esac

  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) relais du bot, mode $MODE ; code : $(git log --oneline -1)"
  date +%s > "$DERNIER"
  marqueur debut "$MODE" || exit 1             # marqueur non publié : pas de relais (il ne protège rien)
  # 6. Un passage GitHub lancé juste avant le marqueur ? On laisse à GitHub le temps d'apparaître, puis on revérifie :
  #    on ne continue que si GitHub RÉPOND et n'a aucun passage du bot (code 0).
  sleep 90
  timeout 3m uv run python relais_bot.py github </dev/null; G=$?
  if [ $G != 0 ]; then
    echo "passage GitHub en cours, GitHub injoignable ou erreur (code $G) : le relais s'efface"; marqueur fin; exit 0
  fi
  timeout -k 30s 5m bash serveur/lecteur.sh </dev/null
  timeout -k 1m 10m uv run --with google-cloud-bigquery==3.27.0 python gdelt_bq.py --mode court </dev/null || true
  # 7. Battement juste avant le bot, puis dernière vérification de GitHub.
  if ! { marqueur vu "$MODE" && timeout 3m uv run python relais_bot.py github </dev/null; }; then
    echo "lancement annulé (marqueur non publié, ou passage GitHub apparu / GitHub injoignable)"; marqueur fin; exit 1
  fi
  # 8. Le bot, dans son propre groupe de processus (arrêt complet possible), environnement identique au workflow GitHub.
  setsid timeout -k 2m 120m uv run python relais_bot.py lancer "$MODE" </dev/null &
  BOT=$!
  OK=$(date +%s)
  while kill -0 "$BOT" 2>/dev/null; do
    for _ in $(seq 30); do kill -0 "$BOT" 2>/dev/null || break; sleep 10; done     # 5 minutes
    kill -0 "$BOT" 2>/dev/null || break
    # un seul essai par battement (au plus ~6 min) : le contrôle des 15 minutes reste tenu avant les 30 de validité
    if ESSAIS=1 marqueur vu "$MODE" >/dev/null; then OK=$(date +%s)
    elif [ $(( $(date +%s) - OK )) -ge 900 ]; then
      echo "battement impossible depuis 15 minutes : bot ARRÊTÉ avant l'expiration du marqueur"
      kill -TERM -- -"$BOT" 2>/dev/null; sleep 30; kill -KILL -- -"$BOT" 2>/dev/null
    fi
  done
  wait "$BOT"; CODE=$?
  echo "bot terminé, code $CODE"
  timeout -k 1m 15m uv run --with huggingface_hub==0.26.2 python archiver_captures.py </dev/null || true
  git add registre
  if ! git diff --cached --quiet; then
    git commit -q -m "registre : prévisions du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
    pousser || CODE=1
  fi
  marqueur fin || CODE=1
  date +%s > "$DERNIER"
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) fin du relais (code $CODE)"
  exit $CODE
) >> "$JOURNAL" 2>&1
CODE=$?
tail -n 3000 "$JOURNAL" > "$JOURNAL.tmp" && mv "$JOURNAL.tmp" "$JOURNAL"
exit $CODE
