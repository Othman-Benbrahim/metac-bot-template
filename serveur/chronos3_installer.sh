#!/usr/bin/env bash
# 2026-12-11 (demande de l'auteur, 23 h 17 : ONNX Runtime au lieu de PyTorch). Installation unique, rejouable :
#  1. environnement TEMPORAIRE /tmp/c3export (PyTorch pour processeur + versions de l'essai) : export du réseau en ONNX
#     dans ~/modeles/chronos3 et contrôle du portage contre la bibliothèque d'origine (échec si écart sur σ > 1e-3) ;
#     l'environnement et le cache du modèle sont supprimés ensuite (rien de lourd ne reste à part le .onnx, ≈ 480 Mo) ;
#  2. environnement durable ~/venv-chronos3-onnx : onnxruntime + numpy seulement.
set -euo pipefail
T=/tmp/c3export
D="$HOME/modeles/chronos3"
trap 'rm -rf "$T"' EXIT
if [ ! -s "$D/chronos3_small.onnx.data" ] || [ ! -s "$D/niveaux.json" ]; then
  rm -rf "$T"; uv venv -q --python 3.12 "$T/venv"
  uv pip install -q --python "$T/venv/bin/python" --torch-backend cpu torch==2.9.1 transformers==5.27.1 \
    chronos-forecasting==3.0.0 numpy==2.3.5 onnx==1.23.2 onnxscript onnxruntime==1.32.0
  HF_HOME="$T/hf" PYTHONPATH=. "$T/venv/bin/python" -u mise_au_point/chronos3_onnx_export.py "$D"
fi
V="$HOME/venv-chronos3-onnx"
[ -x "$V/bin/python" ] || uv venv -q --python 3.12 "$V"
uv pip install -q --python "$V/bin/python" onnxruntime==1.32.0 numpy==2.3.5
"$V/bin/python" -c "import onnxruntime, numpy; print('onnxruntime', onnxruntime.__version__, 'numpy', numpy.__version__)"
rm -rf "$HOME/venv-chronos3"  # ancien environnement PyTorch, s'il existe
du -sh "$V" "$D" 2>/dev/null || true
df -h / | tail -1
