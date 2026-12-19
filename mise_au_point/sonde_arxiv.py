"""Sonde (2026-12-19, demande de l'auteur : trouver pourquoi arXiv répond 429 à la veille depuis le 17/12) : quatre
requêtes espacées de 5 s depuis le serveur ; statut, en-têtes utiles (Retry-After…), début du corps. robots.txt lu
d'abord (règle du projet). À retirer après lecture."""
import time

import httpx

UA = {"User-Agent": "alphabet-bot-veille/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
with httpx.Client(headers=UA, timeout=60, follow_redirects=False) as c:
    for url in ("https://export.arxiv.org/robots.txt",
                "https://export.arxiv.org/api/query?search_query=ti:forecasting&max_results=1",
                "http://export.arxiv.org/api/query?search_query=cat:cs.AI&max_results=0",
                "https://rss.arxiv.org/rss/cs.AI"):
        try:
            r = c.get(url)
            h = {k: v for k, v in r.headers.items() if k.lower() in ("retry-after", "x-ratelimit-limit",
                 "x-ratelimit-remaining", "x-ratelimit-reset", "server", "location", "via", "cf-ray", "x-cache")}
            print(f"{url} -> {r.status_code} {h}")
            print("   ", r.text[:300].replace("\n", " ") if "robots" in url or r.status_code != 200 else f"{len(r.text)} car.")
        except Exception as e:
            print(f"{url} -> {type(e).__name__} {e}"[:300])
        time.sleep(5)
    try:
        print("IP sortante :", c.get("https://api.ipify.org").text[:40].split(".")[0] + ".x.x.x")
    except Exception as e:
        print("IP sortante : ?", type(e).__name__)
