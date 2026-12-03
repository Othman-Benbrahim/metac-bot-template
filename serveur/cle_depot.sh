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
ssh-keyscan -T 15 github.com </dev/null >> ~/.ssh/known_hosts 2>/dev/null
sort -u ~/.ssh/known_hosts -o ~/.ssh/known_hosts
# Lecture par https (toujours possible), écriture par la clé de déploiement.
git -C "$DEPOT" remote set-url --push origin git@github-depot:Othman-Benbrahim/metac-bot-template.git
git -C "$DEPOT" config user.name "alphabet-bot"
git -C "$DEPOT" config user.email "alphabet-bot@users.noreply.github.com"
echo "== CLÉ PUBLIQUE À COLLER DANS GITHUB (une seule ligne) :"
cat "$CLE.pub"
echo "== Essai d'accès en écriture :"
# GitHub répond toujours avec un code d'erreur à « ssh -T » ; on lit donc le message, pas le code.
REPONSE=$(ssh -n -o BatchMode=yes -T github-depot 2>&1 || true)   # -n : ne pas avaler la suite du script (lu sur l'entrée)
if printf '%s' "$REPONSE" | grep -q "successfully authenticated"; then
  echo "ACCÈS OK"
  if git -C "$DEPOT" push --dry-run origin HEAD:refs/heads/essai-ecriture-serveur </dev/null >/dev/null 2>&1; then echo "ÉCRITURE OK"
  else echo "ÉCRITURE REFUSÉE : vérifier la case « Allow write access »"; fi
else
  echo "pas encore autorisée (normal tant que la clé n'est pas collée dans GitHub)"
  printf '%s\n' "$REPONSE" | grep -v "^Warning" | head -2
fi
