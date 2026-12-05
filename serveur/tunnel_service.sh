#!/usr/bin/env bash
# 2026-12-05 (décision de l'auteur) : tunnel Cloudflare vers le service de recherche (serveur/recherche_api.py, écoute
# sur 127.0.0.1:8787). Aucun port ouvert sur le serveur : cloudflared établit une connexion SORTANTE vers Cloudflare,
# qui sert l'adresse publique (https://recherche.visiondufutur.com, déclarée dans le tableau de bord Cloudflare).
# Lancé toutes les 5 minutes par la crontab : installe cloudflared depuis le dépôt apt officiel de Cloudflare s'il
# manque, démarre le tunnel s'il est arrêté, le relance si le jeton a changé. Le jeton (secret GitHub
# CLOUDFLARE_TUNNEL_TOKEN, recopié dans ~/alphabet/secrets/env) passe par la variable TUNNEL_TOKEN, jamais en argument
# (il n'apparaît pas dans la liste des processus) ; il n'est jamais écrit dans un journal.
set -u
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
BASE="$HOME/alphabet"
ETAT="$BASE/tunnel"
PIDF="$ETAT/tunnel.pid"
EMPF="$ETAT/jeton.sha256"
LOG="$ETAT/tunnel.log"
mkdir -p "$ETAT"
# shellcheck disable=SC1091
source "$BASE/secrets/env"
[ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ] || exit 0                    # pas encore de jeton : rien à faire
if ! command -v cloudflared >/dev/null 2>&1; then
  echo "$(date -u +%FT%TZ) installation de cloudflared (dépôt apt officiel de Cloudflare)" >> "$LOG"
  sudo mkdir -p --mode=0755 /usr/share/keyrings
  curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
  echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' \
    | sudo tee /etc/apt/sources.list.d/cloudflared.list >/dev/null
  sudo apt-get update -qq >> "$LOG" 2>&1 && sudo apt-get -y -qq install cloudflared >> "$LOG" 2>&1 \
    || { echo "$(date -u +%FT%TZ) échec de l'installation" >> "$LOG"; exit 1; }
fi
EMP=$(printf '%s' "$CLOUDFLARE_TUNNEL_TOKEN" | sha256sum | cut -c1-16)
if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
  [ "$(cat "$EMPF" 2>/dev/null)" = "$EMP" ] && exit 0
  kill "$(cat "$PIDF")" 2>/dev/null; sleep 2
fi
TUNNEL_TOKEN="$CLOUDFLARE_TUNNEL_TOKEN" setsid nohup cloudflared tunnel --no-autoupdate run >> "$LOG" 2>&1 < /dev/null &
echo $! > "$PIDF"
echo "$EMP" > "$EMPF"
echo "$(date -u +%FT%TZ) tunnel démarré (pid $!)" >> "$LOG"
tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
