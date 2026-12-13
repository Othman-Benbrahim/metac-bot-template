"""Sonde : API publique du Russia Fossil Tracker (CREA), 2026-12-13 (accord de l'auteur, 11 h 50 « oui si c'est
possible »). Lit robots.txt, essaie quelques points d'accès connus, affiche code, type et début de réponse."""
import httpx

import politesse

BASE = "https://api.russiafossiltracker.com"
ESSAIS = ["/v0/counter?format=csv&aggregate_by=date,commodity_group&date_from=2022-02-24&date_to=2022-03-05",
          "/v0/counter?format=json&aggregate_by=date,commodity_group&date_from=2022-02-24&date_to=2022-03-05",
          "/v0/counter_last?format=json",
          "/v0/overland?format=csv&date_from=2022-02-24&date_to=2022-02-26",
          "/"]
with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
    try:
        r = c.get(BASE + "/robots.txt")
        print("robots.txt :", r.status_code, r.text[:300].replace("\n", " | "))
    except Exception as e:
        print("robots.txt :", type(e).__name__)
    for e in ESSAIS:
        u = BASE + e
        if not politesse.autorise(c, u):
            print(e, ": interdit par robots.txt")
            continue
        try:
            r = c.get(u)
            print(e, ":", r.status_code, r.headers.get("content-type", ""), len(r.content), "octets")
            print("   ", r.text[:400].replace("\n", " | "))
        except Exception as x:
            print(e, ":", type(x).__name__, str(x)[:150])
