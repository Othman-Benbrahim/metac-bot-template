#!/usr/bin/env bash
# Installation (et réinstallation) du serveur Oracle. Lancé par le workflow « Serveur Oracle : installer ».
# Sans risque à relancer : chaque étape vérifie ce qui existe déjà. Ne lance AUCUNE automatisation.
# Le code vient uniquement du dépôt GitHub (seule source) ; on ne modifie jamais le code à la main sur le serveur.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
BASE="$HOME/alphabet"
DEPOT="$BASE/metac-bot-template"

echo "== 1. Système : mises à jour et outils de base"
sudo apt-get update -qq
sudo apt-get -y -qq -o Dpkg::Options::=--force-confold upgrade
sudo apt-get -y -qq install git curl jq build-essential ca-certificates libgeos-dev >/dev/null   # libgeos : EmoAtlas, shapely
sudo timedatectl set-timezone Etc/UTC || true   # même fuseau que les cron de GitHub

echo "== 2. Outil uv et Python 3.11"
if ! command -v uv >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
fi
export PATH="$HOME/.local/bin:$PATH"
uv --version
uv python install 3.11 >/dev/null
uv python find 3.11

echo "== 3. Code du dépôt"
mkdir -p "$BASE"
if [ -d "$DEPOT/.git" ]; then
  git -C "$DEPOT" fetch -q origin main
  git -C "$DEPOT" reset -q --hard origin/main   # le serveur suit toujours exactement le dépôt
else
  git clone -q https://github.com/Othman-Benbrahim/metac-bot-template.git "$DEPOT"
fi
git -C "$DEPOT" log --oneline -1

echo "== 4. Dépendances Python"
cd "$DEPOT"
uv sync --locked --python 3.11 -q
uv run python -c "import forecasting_tools, fastembed, numpy, scipy; print('modules principaux : OK')"

echo "== 5. Clés"
if [ -f "$BASE/secrets/env" ]; then
  echo "fichier de clés présent, $(grep -c '^export ' "$BASE/secrets/env") clés, droits $(stat -c %a "$BASE/secrets/env")"
else
  echo "fichier de clés ABSENT"; exit 1
fi

echo "== 6. Essai hors ligne (tests des coûts, sans appel payant)"
uv run python -m pytest -q tests/test_couts.py 2>&1 | tail -3

echo "== Bilan"
df -h / | tail -1
free -h | sed -n 2p
echo "Installation terminée. Aucune automatisation n'est lancée."
