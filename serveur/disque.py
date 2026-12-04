"""Relevé de la place disque du serveur Oracle (2026-12-04, décision de l'auteur : un indicateur discret sur la page
Metaculus). Écrit registre/serveur-disque.json : disque total et utilisé, et les plus gros dossiers suivis.
    python serveur/disque.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

SORTIE = Path("registre") / "serveur-disque.json"
SEUIL_ALERTE = 0.80
SUIVIS = ["~/alphabet/metac-bot-template", "~/alphabet/bot-relais", "~/alphabet/bot-relais-marqueur",
          "~/alphabet/emo", "~/alphabet/lecteur-local", "~/alphabet/journaux", "~/.cache", "~/.local/share/uv"]


def du(chemin: str) -> int | None:
    p = Path(chemin).expanduser()
    if not p.exists():
        return None
    try:
        r = subprocess.run(["du", "-sb", str(p)], capture_output=True, text=True, timeout=300)
        return int(r.stdout.split()[0])
    except Exception:
        return None


def releve(racine: str = "/") -> dict:
    t = shutil.disk_usage(racine)
    part = t.used / t.total if t.total else 0.0
    dossiers = {c: du(c) for c in SUIVIS}
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "total_octets": t.total,
            "utilise_octets": t.used, "libre_octets": t.free, "part_utilisee": round(part, 3),
            "alerte": part >= SEUIL_ALERTE, "dossiers": {k: v for k, v in dossiers.items() if v is not None}}


def principal() -> int:
    r = releve()
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"disque : {r['part_utilisee']:.0%} utilisé ({r['utilise_octets'] / 1e9:.1f} Go sur {r['total_octets'] / 1e9:.0f})")
    if r["alerte"]:
        print(f"::warning::disque du serveur utilisé à plus de {SEUIL_ALERTE:.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
