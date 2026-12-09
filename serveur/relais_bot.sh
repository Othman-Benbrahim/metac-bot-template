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
# Couper le relais : tout de suite, un fichier serveur/relais-coupe dans le dépôt (moyen sûr) ; ou la variable du dépôt
# ALPHABET_RELAIS=0, recopiée sur le serveur par le workflow GitHub « Serveur Oracle : installer » (seulement si GitHub
# Actions tourne). Limite déclarée : si GitHub ne répond pas (API ou git), pas de
# relais (le marqueur ne pourrait pas protéger) ; le relais couvre les cas où GitHub répond mais n'a pas lancé le bot.
set -uo pipefail
BASE="$HOME/alphabet"; PRINCIPAL="$BASE/metac-bot-template"
ARBRE="$BASE/bot-relais"; MARQ="$BASE/bot-relais-marqueur"
JOURNAL="$BASE/journaux/relais_bot.log"; DERNIER="$BASE/relais-dernier"; RENVOIS="$BASE/relais-renvois"
VU="$BASE/relais-vu"        # heure (secondes) écrite dans le dernier marqueur publié avec succès ; lue par la garde
export RELAIS_VU="$VU"
mkdir -p "$BASE/journaux"
export PATH="$HOME/.local/bin:$PATH"

exec 8>/tmp/alphabet-bot.lock
flock -n 8 || exit 0                       # un relais est déjà en cours

# Relecture du 4 déc. : les arbres de travail partagent refs/remotes/origin/main avec le dépôt principal ; des « fetch »
# simultanés se disputent ce verrou. Dans les arbres du relais, on lit main par FETCH_HEAD (propre à chaque arbre), sans
# toucher la référence partagée (--refmap= vide). Seul le « fetch » initial du dépôt principal (création des arbres)
# la met à jour ; une collision y fait seulement sauter le tour.
lire_main() { timeout 2m git fetch -q --refmap= origin main </dev/null; }

pousser() {   # dans le dossier courant : rebase sur main puis push, ${ESSAIS:-5} essais (règles de serveur/tache.sh)
  for essai in $(seq "${ESSAIS:-5}"); do
    if lire_main && git rebase -q -X theirs FETCH_HEAD </dev/null && timeout 2m git push -q origin HEAD:main </dev/null; then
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
  # Succès d'un « debut » ou « vu » : l'heure prise AVANT d'écrire le marqueur (donc au plus tôt que celle qu'il porte)
  # est notée dans $VU ; la garde des 15 minutes part de cette heure-là.
  local T; T=$(date +%s)
  ( cd "$MARQ" || exit 1
    git rebase --abort 2>/dev/null || true
    lire_main && git reset -q --hard FETCH_HEAD || exit 1
    python3 relais_bot.py marquer "$1" "${2:-}" >/dev/null || exit 1
    git add -f registre/relais-bot.json
    git diff --cached --quiet && { echo "marqueur inchangé ($1)"; exit 1; }
    git commit -q -m "registre : relais du bot : $1 du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
    pousser ) || return 1
  case "$1" in debut|vu) echo "$T" > "$VU.tmp" && mv "$VU.tmp" "$VU" ;; esac
  return 0
}

vu_age() { local v; v=$(cat "$VU" 2>/dev/null); case "$v" in ''|*[!0-9]*) v=0;; esac; echo $(( $(date +%s) - v )); }

(
  # shellcheck disable=SC1091
  source "$BASE/secrets/env"
  timeout 2m git -C "$PRINCIPAL" fetch -q origin main </dev/null || { echo "dépôt injoignable : rien ce tour-ci"; exit 1; }
  arbre "$MARQ" || exit 1
  arbre "$ARBRE" || exit 1

  # 1. Verrou obtenu : aucun relais ne tourne ici. Un marqueur encore actif sur main est donc orphelin (serveur
  #    redémarré, envoi raté) : on le clôt AVANT tout le reste (interrupteurs compris), pour rendre la main à GitHub.
  #    Un bot du relais encore vivant sans lanceur (ne devrait pas arriver : il meurt avec lui) est d'abord arrêté.
  #    Seuls les bots qui tournent dans l'arbre du relais sont visés (un bot lancé à la main ailleurs n'est pas touché).
  orphelins() { for p in $(pgrep -f "alphabet_bot.py --mode" 2>/dev/null); do
                  [ "$(readlink "/proc/$p/cwd" 2>/dev/null)" = "$ARBRE" ] && echo "$p"; done; }
  if [ -n "$(orphelins)" ]; then
    echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) bot du relais orphelin : arrêt"
    kill -TERM $(orphelins) 2>/dev/null; sleep 30; kill -KILL $(orphelins) 2>/dev/null; sleep 5
    [ -n "$(orphelins)" ] && { echo "bot orphelin impossible à arrêter : marqueur laissé"; exit 1; }
  fi
  ( cd "$MARQ" && git rebase --abort 2>/dev/null; cd "$MARQ" && lire_main && git reset -q --hard FETCH_HEAD \
    && python3 relais_bot.py actif >/dev/null ) && { echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) marqueur orphelin clos"; marqueur fin; }

  # 2. Interrupteurs
  [ "${ALPHABET_RELAIS:-1}" = "0" ] && exit 0
  [ -e "$MARQ/serveur/relais-coupe" ] && exit 0

  cd "$ARBRE" || exit 1
  git rebase --abort 2>/dev/null || true
  # 3. Un enregistrement resté local après un envoi raté (prévisions déjà postées) : on le renvoie ; après 4 échecs de
  #    suite, il est abandonné (signalé dans le journal) pour ne pas bloquer le relais indéfiniment.
  lire_main || { echo "dépôt injoignable"; exit 1; }
  if [ -n "$(git log --oneline FETCH_HEAD..HEAD 2>/dev/null)" ]; then
    echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) renvoi d'un enregistrement resté local"
    if pousser; then rm -f "$RENVOIS"
    else
      n=$(cat "$RENVOIS" 2>/dev/null); case "$n" in ''|*[!0-9]*) n=0;; esac; n=$((n + 1)); echo $n > "$RENVOIS"
      [ $n -lt 4 ] && exit 1
      echo "ABANDON de l'enregistrement local après 4 échecs : $(git log --oneline FETCH_HEAD..HEAD | tr '\n' ' ')"; rm -f "$RENVOIS"
    fi
  fi
  lire_main && git reset -q --hard FETCH_HEAD || { echo "mise à jour du code impossible"; exit 1; }
  git clean -fdq -- registre 2>/dev/null || true     # restes non suivis d'un bot arrêté en cours de route
  uv sync --locked -q </dev/null || exit 1
  export LITELLM_LOCAL_MODEL_COST_MAP=True

  # 4. Écart entre deux relais. 2026-12-09 (le serveur est devenu le lanceur principal ; relecture indépendante) : compté
  #    depuis le DÉBUT du bot précédent, 15 minutes après un passage réussi (comme l'ancien veilleur GitHub), 60 minutes
  #    après un échec (un bot qui plante ne relance pas des appels payants toutes les 15 minutes).
  #    Fichier : « <début en secondes> <écart en secondes> » (ancien format, un seul nombre : écart de 60 minutes).
  read -r d e < "$DERNIER" 2>/dev/null; case "${d:-}" in ''|*[!0-9]*) d=0;; esac; case "${e:-}" in ''|*[!0-9]*) e=3600;; esac
  [ $(( $(date +%s) - d )) -lt "$e" ] && exit 0
  # 5. Horloge synchronisée exigée (le marqueur est daté par le serveur et lu par GitHub).
  [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = "yes" ] || { echo "horloge non synchronisée : pas de relais"; exit 1; }

  MODE=$(timeout 5m uv run python relais_bot.py decider </dev/null 2>>"$JOURNAL.decisions" | tail -1)
  tail -n 2000 "$JOURNAL.decisions" > "$JOURNAL.decisions.tmp" 2>/dev/null && mv "$JOURNAL.decisions.tmp" "$JOURNAL.decisions"
  case "$MODE" in minibench|tournament) ;; *) exit 0 ;; esac

  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) relais du bot, mode $MODE ; code : $(git log --oneline -1)"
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
  if ! { ESSAIS=1 marqueur vu "$MODE" && timeout 3m uv run python relais_bot.py github </dev/null && [ "$(vu_age)" -lt 600 ]; }; then
    echo "lancement annulé (marqueur non publié, ou passage GitHub apparu / GitHub injoignable)"; marqueur fin; exit 1
  fi
  # 8. Le bot, dans son propre groupe de processus (arrêt complet possible), environnement identique au workflow GitHub.
  #    Deux gardes indépendantes arrêtent le bot si le dernier marqueur publié a plus de 15 minutes (il en vaut 30) :
  #    celle de ce script (contrôle toutes les 10 s) et celle de relais_bot.lancer_bot, dans l'arbre du bot, qui tient
  #    même si ce script meurt (plus aucun battement → le bot s'arrête de lui-même).
  DEBUT=$(date +%s); echo "$DEBUT 3600" > "$DERNIER"     # 60 minutes tant que l'issue n'est pas connue
  setsid timeout -k 2m 120m uv run python relais_bot.py lancer "$MODE" </dev/null &
  BOT=$!
  PROCHAIN=$(( $(date +%s) + 300 ))
  while kill -0 "$BOT" 2>/dev/null; do
    sleep 10
    kill -0 "$BOT" 2>/dev/null || break
    if [ "$(vu_age)" -ge 900 ]; then
      echo "dernier marqueur publié il y a plus de 15 minutes : bot ARRÊTÉ avant son expiration"
      kill -TERM -- -"$BOT" 2>/dev/null; sleep 20; kill -KILL -- -"$BOT" 2>/dev/null; break
    fi
    if [ "$(date +%s)" -ge "$PROCHAIN" ]; then
      ESSAIS=1 marqueur vu "$MODE" >/dev/null || echo "battement raté ($(date -u +%H:%M))"
      PROCHAIN=$(( $(date +%s) + 300 ))
    fi
  done
  wait "$BOT"; CODE=$?
  # Relecture du 4 déc. : « timeout » peut sortir alors que le bot vit encore (uv ou le lanceur mort seul). On arrête tout
  # le groupe, et on ne publie « fin » qu'une fois le groupe vide ; sinon le marqueur expire de lui-même (30 min) et la
  # garde du lanceur arrête le bot avant.
  if pgrep -g "$BOT" >/dev/null 2>&1; then
    echo "processus du bot encore vivants après la fin de « timeout » : arrêt du groupe"
    kill -TERM -- -"$BOT" 2>/dev/null; sleep 30; kill -KILL -- -"$BOT" 2>/dev/null; sleep 5
  fi
  if pgrep -g "$BOT" >/dev/null 2>&1; then
    echo "le groupe du bot ne s'arrête pas : « fin » NON publiée (le marqueur expirera seul)"; exit 1
  fi
  echo "bot terminé, code $CODE"
  marqueur fin || CODE=1                       # tout de suite : GitHub retrouve la main sans attendre l'archivage
  timeout -k 1m 15m uv run --with huggingface_hub==0.26.2 python archiver_captures.py </dev/null || true
  git add registre
  if ! git diff --cached --quiet; then
    git commit -q -m "registre : prévisions du $(date -u +%Y-%m-%dT%H:%MZ) (serveur, relais)"
    pousser || CODE=1
  fi
  if [ "$CODE" = 0 ]; then echo "$DEBUT 900" > "$DERNIER"; else echo "$(date +%s) 3600" > "$DERNIER"; fi
  echo "=== $(date -u +%Y-%m-%dT%H:%M:%SZ) fin du relais (code $CODE)"
  exit $CODE
) >> "$JOURNAL" 2>&1
CODE=$?
tail -n 3000 "$JOURNAL" > "$JOURNAL.tmp" && mv "$JOURNAL.tmp" "$JOURNAL"
exit $CODE
