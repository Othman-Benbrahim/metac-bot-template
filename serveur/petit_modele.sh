#!/usr/bin/env bash
# 2026-12-11 (ajout de l'auteur à 16 h 23, préenregistrement hypotheses-actualite.md) : installe llama.cpp sur le serveur
# pour le petit modèle (Qwen3 4B Instruct Q4_K_M). Seul le programme reste installé (quelques dizaines de Mo) ; le
# fichier du modèle (environ 2,5 Go) est téléchargé dans /tmp au début d'un lot et effacé à la fin (règle de l'auteur :
# pas de fichiers de plusieurs Go sur le serveur). Rejouable : ne refait rien si llama-server existe déjà.
set -euo pipefail
DEST="$HOME/llama.cpp"
if [ -x "$DEST/build/bin/llama-server" ]; then echo "llama.cpp déjà installé : $("$DEST/build/bin/llama-server" --version 2>&1 | head -1)"; exit 0; fi
command -v cmake >/dev/null && command -v g++ >/dev/null || { sudo -n apt-get update -q && sudo -n apt-get install -y -q cmake build-essential git; }
rm -rf "$DEST"
git clone -q --depth 1 https://github.com/ggml-org/llama.cpp "$DEST"
cd "$DEST"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DGGML_NATIVE=ON -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF >/dev/null
cmake --build build --target llama-server -j "$(nproc)" >/dev/null
# on ne garde que le programme : sources et objets effacés
find build -mindepth 1 -maxdepth 1 ! -name bin -exec rm -rf {} +
find . -mindepth 1 -maxdepth 1 ! -name build -exec rm -rf {} +
echo "installé : $(build/bin/llama-server --version 2>&1 | head -1) ; place : $(du -sh "$DEST" | cut -f1)"
# essai : téléchargement, une question, effacement
cd "$HOME/alphabet/metac-bot-template"
uv run python - <<'PY'
import hypotheses_actualite as ha, time
t = time.time()
with ha.PetitModele() as pm:
    print("démarré en", round(time.time() - t), "s")
    t = time.time()
    print(pm.demander("Réponds en JSON.", 'Donne {"ok": true}.'), "en", round(time.time() - t), "s")
print("fichier du modèle effacé :", not ha.PetitModele().fichier.exists())
PY
df -h / | tail -1
