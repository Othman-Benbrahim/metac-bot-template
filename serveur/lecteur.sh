#!/usr/bin/env bash
# Met à jour la copie de lecteur-local (dépôt public, lecture seule) et la rend visible sous ./lecteur, comme l'étape
# « actions/checkout » des workflows (briefs : listes validées du filtre et des compartiments). 2026-12-04.
set -e
L="$HOME/alphabet/lecteur-local"
if [ -d "$L/.git" ]; then git -C "$L" fetch -q origin && git -C "$L" reset -q --hard origin/HEAD
else git clone -q https://github.com/Othman-Benbrahim/lecteur-local.git "$L"; fi
ln -sfn "$L" lecteur
