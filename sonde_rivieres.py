"""Sonde du puits rivières sur les vraies agences (2026-12-05), avant toute mise en service.
Écrit registre/sonde-rivieres.json : pour chaque cas, station retenue, nombre de points, premier et dernier jour,
dernière valeur, ou l'erreur. Tourne sur le serveur (l'espace de travail de Claude n'atteint pas ces sites).
    uv run python sonde_rivieres.py
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import puits_rivieres as pr

CAS = [
    {"pays": "US", "cours_d_eau": "Mississippi River", "lieu": "St. Louis", "latitude": 38.627, "longitude": -90.199, "mesure": "debit"},
    {"pays": "US", "cours_d_eau": "Mississippi River", "lieu": "Memphis", "latitude": 35.149, "longitude": -90.049, "mesure": "hauteur"},
    {"pays": "DE", "cours_d_eau": "Rhine", "lieu": "Kaub", "latitude": 50.085, "longitude": 7.765, "mesure": "hauteur"},
    {"pays": "DE", "cours_d_eau": "Elbe", "lieu": "Dresden", "latitude": 51.054, "longitude": 13.739, "mesure": "hauteur"},
    {"pays": "FR", "cours_d_eau": "la Seine", "lieu": "Paris", "latitude": 48.844, "longitude": 2.366, "mesure": "debit"},
    {"pays": "FR", "cours_d_eau": "le Rhône", "lieu": "Beaucaire", "latitude": 43.807, "longitude": 4.644, "mesure": "debit"},
    {"pays": "GB", "cours_d_eau": "River Thames", "lieu": "Kingston", "latitude": 51.415, "longitude": -0.309, "mesure": "debit"},
    {"pays": "CA", "cours_d_eau": "Fraser River", "lieu": "Hope", "latitude": 49.386, "longitude": -121.452, "mesure": "debit"},
]


async def un(c: dict) -> dict:
    try:
        r = await pr.rivieres(**c, debut="2016-01-01")
        p = r["points"]
        return {**c, "ok": bool(p), "titre": r["titre"], "station": r.get("station"), "n": len(p),
                "premier": p[0]["date"] if p else None, "dernier": p[-1]["date"] if p else None,
                "derniere_valeur": p[-1]["valeur"] if p else None, "url": r["url"]}
    except Exception as e:
        return {**c, "ok": False, "erreur": f"{type(e).__name__}: {str(e)[:400]}"}


async def principal() -> int:
    res = [await un(c) for c in CAS]
    out = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "reussis": sum(r["ok"] for r in res),
           "cas": res}
    Path("registre/sonde-rivieres.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for r in res:
        print(r["pays"], r["cours_d_eau"], r["lieu"], "→", r.get("titre") or r.get("erreur"), r.get("n"), r.get("dernier"))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(principal()))
