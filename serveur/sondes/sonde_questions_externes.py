"""Sonde : listes publiques de questions de Manifold, Polymarket et Kalshi (2026-12-13, proposition n°1 de l'auteur,
« Applique celle ci déjà »). Seuls les champs titre / date / identifiant / catégorie sont affichés : jamais les cotes."""
import httpx

import politesse

ESSAIS = ["https://api.manifold.markets/v0/markets?limit=3&sort=created-time&order=desc",
          "https://gamma-api.polymarket.com/markets?limit=3&order=createdAt&ascending=false",
          "https://gamma-api.polymarket.com/events?limit=3&order=createdAt&ascending=false",
          "https://api.elections.kalshi.com/trade-api/v2/events?limit=3&status=open",
          "https://api.elections.kalshi.com/trade-api/v2/markets?limit=3&status=open"]
GARDE = ("question", "title", "createdTime", "createdAt", "created_time", "open_time", "slug", "id", "event_ticker",
         "category", "groupSlugs", "series_ticker", "sub_title")
with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
    for u in ESSAIS:
        if not politesse.autorise(c, u):
            print(u, ": interdit par robots.txt")
            continue
        try:
            r = c.get(u)
            d = r.json()
            L = d if isinstance(d, list) else (d.get("events") or d.get("markets") or [])
            print(u, ":", r.status_code, len(L), "éléments ; clés :", sorted(L[0])[:40] if L else d.keys())
            for x in L[:3]:
                print("   ", {k: x[k] for k in GARDE if k in x})
        except Exception as x:
            print(u, ":", type(x).__name__, str(x)[:150])
