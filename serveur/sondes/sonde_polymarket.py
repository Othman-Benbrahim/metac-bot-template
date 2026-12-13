"""Sonde : pagination de la liste des événements de Polymarket (2026-12-13 ; la collecte a reçu un 422)."""
import httpx

import politesse

U = "https://gamma-api.polymarket.com/events"
ESSAIS = [{"limit": 500, "offset": 0, "order": "createdAt", "ascending": "false"},
          {"limit": 100, "offset": 0, "order": "createdAt", "ascending": "false"},
          {"limit": 100, "offset": 1000, "order": "createdAt", "ascending": "false"},
          {"limit": 100, "offset": 0, "order": "createdAt", "ascending": "false", "closed": "false"},
          {"limit": 100, "offset": 0, "order": "createdAt", "ascending": "false", "exclude_tag_id": "21"},
          {"limit": 100, "offset": 0, "order": "createdAt", "ascending": "false", "tag_slug": "politics"}]
with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60) as c:
    for p in ESSAIS:
        r = c.get(U, params=p)
        try:
            L = r.json()
        except Exception:
            L = []
        if not isinstance(L, list):
            print(p, r.status_code, str(L)[:200]); continue
        ud = sum("up or down" in (x.get("title") or "").lower() for x in L)
        print(p, r.status_code, len(L), "up/down", ud, "dates", L[0].get("createdAt", "")[:16] if L else "", L[-1].get("createdAt", "")[:16] if L else "")
        politesse.pause_api(r)
