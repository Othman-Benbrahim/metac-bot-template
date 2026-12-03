#!/usr/bin/env bash
# Crée (une seule fois) la clé de déploiement du serveur et prépare git pour écrire dans le dépôt.
# Seule la partie PUBLIQUE de la clé est affichée ; la partie privée ne quitte jamais le serveur.
set -euo pipefail
DEPOT="$HOME/alphabet/metac-bot-template"
CLE="$HOME/.ssh/depot_metac"
mkdir -p ~/.ssh && chmod 700 ~/.ssh
[ -f "$CLE" ] || ssh-keygen -q -t ed25519 -N "" -C "serveur-oracle-alphabet" -f "$CLE"
if ! grep -q "Host github-depot" ~/.ssh/config 2>/dev/null; then
  cat >> ~/.ssh/config <<CONF
Host github-depot
  HostName github.com
  User git
  IdentityFile $CLE
  IdentitiesOnly yes
CONF
  chmod 600 ~/.ssh/config
fi
ssh-keyscan -T 15 github.com >> ~/.ssh/known_hosts 2>/dev/null
sort -u ~/.ssh/known_hosts -o ~/.ssh/known_hosts
# Lecture par https (toujours possible), écriture par la clé de déploiement.
git -C "$DEPOT" remote set-url --push origin git@github-depot:Othman-Benbrahim/metac-bot-template.git
git -C "$DEPOT" config user.name "alphabet-bot"
git -C "$DEPOT" config user.email "alphabet-bot@users.noreply.github.com"
echo "== CLÉ PUBLIQUE À COLLER DANS GITHUB (une seule ligne) :"
cat "$CLE.pub"
echo "== Essai d'accès en écriture :"
if ssh -o BatchMode=yes -T github-depot 2>&1 | grep -q "successfully authenticated"; then
  echo "ACCÈS OK"
  git -C "$DEPOT" push --dry-run origin HEAD:main 2>&1 | tail -2 || true
else
  echo "pas encore autorisée (normal tant que la clé n'est pas collée dans GitHub)"
fi
