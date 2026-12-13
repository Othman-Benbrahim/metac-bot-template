#!/usr/bin/env bash
# 2026-12-13 (demande de l'auteur : « llama.cpp sur ampere ») : vitesse du petit modèle sur le serveur Oracle (Ampere).
# Étape 1 : llama.cpp officiel, Qwen3 4B Instruct en Q4_K_M (format actuel) contre Q4_0 (format que llama.cpp réarrange
# pour les puces ARM). Étape 2 : l'image Docker optimisée par Ampere, si Docker est là (sinon on le dit seulement).
# Tout se passe dans /tmp ; les modèles (2 à 2,5 Go) et la compilation sont effacés à la fin (règle de l'auteur).
set -uo pipefail
B=/tmp/banc-llama
rm -rf "$B"; mkdir -p "$B"
trap 'rm -rf "$B"' EXIT
echo "== machine : $(nproc) cœurs, $(free -h | awk '/Mem/{print $2}') de mémoire, $(df -h /tmp | awk 'NR==2{print $4}') libres dans /tmp"
lscpu | grep -E "Model name|Flags" | cut -c1-300
echo "== 1. llama-bench officiel"
git clone -q --depth 1 https://github.com/ggml-org/llama.cpp "$B/src"
cmake -S "$B/src" -B "$B/build" -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF -DGGML_NATIVE=ON -DLLAMA_BUILD_TESTS=OFF >/dev/null
cmake --build "$B/build" --target llama-bench -j "$(nproc)" >/dev/null 2>&1 || { echo "compilation échouée"; exit 1; }
BENCH="$B/build/bin/llama-bench"
for q in Q4_K_M Q4_0; do
  f="Qwen3-4B-Instruct-2507-$q.gguf"
  curl -sfL -o "$B/$f" "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/$f" || { echo "$f : téléchargement impossible"; continue; }
  echo "-- $f ($(du -h "$B/$f" | cut -f1))"
  "$BENCH" -m "$B/$f" -p 256 -n 64 -t "$(nproc)" -r 2 2>&1 | grep -E '^\|'
  rm -f "$B/$f"
done
echo "== 2. image Docker d'Ampere"
if command -v docker >/dev/null; then
  echo "Docker présent : $(docker --version)"
  docker manifest inspect amperecomputingai/llama.cpp:latest >/dev/null 2>&1 && echo "image amperecomputingai/llama.cpp disponible" || echo "image introuvable"
else
  echo "Docker absent : l'étape 2 demanderait d'installer Docker (décision de l'auteur)"
fi
echo "== place après nettoyage : $(df -h / | awk 'NR==2{print $4}') libres"
