#!/usr/bin/env bash
# 2026-12-11 (accord de l'auteur, 21 h 58 : exception pour le poids de PyTorch) : environnement à part pour la table
# d'agitation Chronos-3, avec les versions de l'essai, PyTorch pour processeur seulement (pas de paquets CUDA), puis
# préchauffage du modèle (311 Mo). Rejouable.
set -euo pipefail
V="$HOME/venv-chronos3"
[ -x "$V/bin/python" ] || uv venv -q --python 3.12 "$V"
uv pip install -q --python "$V/bin/python" --torch-backend cpu torch==2.9.1 transformers==5.27.1 \
  chronos-forecasting==3.0.0 numpy==2.3.5
"$V/bin/python" -c "import torch, chronos, transformers; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), 'chronos', chronos.__version__, 'transformers', transformers.__version__)"
"$V/bin/python" -c "import torch; from chronos import BaseChronosPipeline; BaseChronosPipeline.from_pretrained('amazon/chronos-3-small', device_map='cpu', torch_dtype=torch.float32); print('modèle en cache')"
du -sh "$V" "$HOME/.cache/huggingface" 2>/dev/null || true
df -h / | tail -1
