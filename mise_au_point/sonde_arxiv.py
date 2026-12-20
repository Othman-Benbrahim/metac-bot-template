"""Sonde (2026-12-20) : temps de réponse de l'API d'arXiv depuis le serveur (veille et série en délai dépassé cette
nuit). Trois requêtes espacées de 15 s, délai 180 s. À retirer après lecture."""
import time

import httpx

UA = {"User-Agent": "alphabet-bot-veille/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
with httpx.Client(headers=UA, timeout=180) as c:
    for q in ("cat:cs.AI", "ti:forecasting AND submittedDate:[202612170000 TO 202612200000]",
              'all:"base rate" OR all:"calibration" OR all:"forecast aggregation"'):
        t0 = time.time()
        try:
            r = c.get("https://export.arxiv.org/api/query", params={"search_query": q, "max_results": 50})
            print(f"{q[:50]:52} -> {r.status_code} en {time.time() - t0:.1f} s, {len(r.text)} car., "
                  f"Retry-After={r.headers.get('retry-after')}")
        except Exception as e:
            print(f"{q[:50]:52} -> {type(e).__name__} après {time.time() - t0:.1f} s")
        time.sleep(15)
