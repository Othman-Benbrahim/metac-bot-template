#!/usr/bin/env bash
# 2026-12-11 (demande de l'auteur, 23 h 17 : ONNX Runtime au lieu de PyTorch). Installation unique, rejouable :
#  1. environnement TEMPORAIRE /tmp/c3export (PyTorch pour processeur + versions de l'essai) : export du réseau en ONNX
#     dans ~/modeles/chronos3 et contrôle du portage contre la bibliothèque d'origine (échec si écart sur σ > 1e-3) ;
#     l'environnement, le cache du modèle et les paquets (UV_NO_CACHE) sont supprimés ensuite : seul le .onnx (≈ 480 Mo)
#     reste ;
#     transformers 5.26.0 et non 5.27.1 (celle de l'essai) : uv du serveur refuse les paquets de moins de 7 jours ;
#     le contrôle compare le portage à la bibliothèque sur le serveur même, avec ces versions.
#  2. environnement durable ~/venv-chronos3-onnx : onnxruntime + numpy seulement.
set -euo pipefail
T=/tmp/c3export
D="$HOME/modeles/chronos3"
trap 'rm -rf "$T"' EXIT
if [ ! -s "$D/chronos3_small.onnx" ] || [ ! -s "$D/chronos3_small.onnx.data" ] || [ ! -s "$D/niveaux.json" ]; then
  rm -rf "$T"; uv venv -q --python 3.12 "$T/venv"
  UV_NO_CACHE=1 uv pip install -q --python "$T/venv/bin/python" --torch-backend cpu torch==2.9.1 transformers==5.26.0 \
    chronos-forecasting==3.0.0 numpy==2.3.5 onnx==1.23.2 onnxscript==0.7.2 onnxruntime==1.32.0
  # l'export s'écrit dans "$D.provisoire" et n'est déplacé vers "$D" que si le contrôle réussit
  HF_HOME="$T/hf" PYTHONPATH=. "$T/venv/bin/python" -u mise_au_point/chronos3_onnx_export.py "$D"
fi
V="$HOME/venv-chronos3-onnx"
[ -x "$V/bin/python" ] || uv venv -q --python 3.12 "$V"
uv pip install -q --python "$V/bin/python" onnxruntime==1.32.0 numpy==2.3.5
"$V/bin/python" -c "import onnxruntime, numpy; print('onnxruntime', onnxruntime.__version__, 'numpy', numpy.__version__)"
du -sh "$V" "$D" 2>/dev/null || true
df -h / | tail -1
