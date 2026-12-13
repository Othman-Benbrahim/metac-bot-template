"""Essai du dernier secours du relais : Qwen de la passerelle (crédits gratuits), 2026-12-13."""
import os

import decouverte_ia as dia

r = dia.demander([{"role": "user", "content": 'Réponds en JSON : {"ok": true, "capitale_france": "..."}'}],
                 dia.Compteur(), env=dict(os.environ, DECOUVERTE_MODELES="passerelle/qwen3.8:27b"))
print("passerelle Qwen :", r)
