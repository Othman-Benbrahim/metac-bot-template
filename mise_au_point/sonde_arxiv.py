"""2026-12-24 : sonde ponctuelle (accord de l'auteur, 10 h 40). UNE seule requête minimale à l'API d'arXiv
(max_results=1), pour savoir si le 429 des 23 et 24/12 vise l'adresse du serveur ou le volume. À retirer après lecture."""
import time
import urllib.error
import urllib.request

URL = "https://export.arxiv.org/api/query?search_query=cat:cs.LG&start=0&max_results=1"
UA = {"User-Agent": "alphabet-bot-veille/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
t = time.time()
try:
    with urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=60) as r:
        corps = r.read()
        print("statut", r.status, "octets", len(corps), "secondes", round(time.time() - t, 2))
        print("entrées", corps.count(b"<entry>"))
except urllib.error.HTTPError as e:
    print("statut", e.code, "secondes", round(time.time() - t, 2))
    for k in ("Retry-After", "Server", "Via", "X-Cache", "Content-Type"):
        print(k, e.headers.get(k))
    print(e.read()[:600])
except Exception as e:
    print("erreur", type(e).__name__, e, "secondes", round(time.time() - t, 2))
