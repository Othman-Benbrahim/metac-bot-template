"""Offre totale quotidienne des stablecoins (préenregistrement marches-stablecoins.md, validé le 2026-12-11 à 2 h 46).

API publique gratuite de DefiLlama, sans clé : https://api.llama.fi/stablecoincharts/all (repli sur
https://stablecoins.llama.fi/stablecoincharts/all). robots.txt respecté. On garde : jour (UTC), offre totale en
dollars (stablecoins indexés sur le dollar). Données de fait (quantités émises), pas des prix de marché.

    uv run python collecte_stablecoins.py
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

import politesse

SORTIE = Path("registre") / "stablecoins.csv"
ADRESSES = ("https://api.llama.fi/stablecoincharts/all", "https://stablecoins.llama.fi/stablecoincharts/all")


def lignes(d) -> list[dict]:
    out = {}
    for x in d if isinstance(d, list) else []:
        try:
            jour = datetime.fromtimestamp(int(x["date"]), tz=timezone.utc).date().isoformat()
            v = (x.get("totalCirculatingUSD") or x.get("totalCirculating") or {}).get("peggedUSD")
            v = float(v)
        except (KeyError, TypeError, ValueError):
            continue
        if v > 0:
            out[jour] = {"jour": jour, "offre_usd": round(v, 0)}
    return [out[j] for j in sorted(out)]


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as client:
        for url in ADRESSES:
            try:
                if not politesse.autorise(client, url):
                    print(f"refusé par robots.txt : {url}")
                    continue
                r = client.get(url)
            except httpx.HTTPError as ex:
                print(f"erreur réseau ({url}) : {str(ex)[:80]}")
                continue
            if r.status_code != 200:
                print(f"HTTP {r.status_code} ({url})")
                continue
            try:
                L = lignes(r.json())
            except ValueError:
                print(f"réponse non JSON ({url})")
                continue
            if not L:
                print(f"aucune ligne lisible ({url})")
                continue
            SORTIE.parent.mkdir(parents=True, exist_ok=True)
            with SORTIE.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=("jour", "offre_usd"))
                w.writeheader()
                w.writerows(L)
            print({"source": url, "jours": len(L), "premier": L[0]["jour"], "dernier": L[-1]["jour"]})
            return 0
    return 1


if __name__ == "__main__":
    sys.exit(principal())
