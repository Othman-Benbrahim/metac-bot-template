"""Sonde : modèles Qwen de la passerelle (crédits gratuits) et contradicteur configuré (2026-12-13). Noms seulement."""
import os

import httpx

base = os.environ.get("ALPHABET_API_BASE") or os.environ.get("OPENAI_API_BASE")
cle = os.environ.get("FANTASY_API_KEY") or os.environ.get("OPENAI_API_KEY")
print("contradicteur configuré :", os.environ.get("ALPHABET_CONTRADICTEUR"))
print("passerelle :", "présente" if base else "absente", "; clé :", "présente" if cle else "absente")
if base and cle:
    r = httpx.get(base.rstrip("/") + "/models", headers={"Authorization": f"Bearer {cle}"}, timeout=30)
    print("modèles :", r.status_code, sorted(str(m.get("id")) for m in r.json().get("data", []))[:60])
