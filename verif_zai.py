"""Vérification du secours Z.AI pour les briefs (2026-12-05, décision de l'auteur 21 h 38).

Un seul appel à GLM-4.7-Flash par le chemin des briefs (brief.appeler), sur un texte neutre ; écrit
registre/verif-zai.json : réussi ou non, durée, jetons comptés par Z.AI, début de la réponse. Jamais la clé.
Le coût réel (0 attendu) se lit dans la console Z.AI : l'API ne rend pas de prix.
    uv run python verif_zai.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import brief

SORTIE = Path("registre/verif-zai.json")
MSG = [{"role": "user", "content": 'Return ONLY this JSON object, filled in: {"faits": ["one short fact about the '
                                   'water cycle"], "langue": "en"}'}]


def principal() -> int:
    t0 = time.monotonic()
    r = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "modele": "zai/glm-4.7-flash"}
    try:
        texte, modele = brief.appeler(MSG, relais=[("zai/glm-4.7-flash", "ZAI_API_KEY")])
        r.update(ok=True, reponse=texte[:300], json_lisible=brief.extraire_json(texte) is not None)
    except Exception as e:
        r.update(ok=False, erreur=str(e)[:400])
    r["secondes"] = round(time.monotonic() - t0, 1)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(principal())
