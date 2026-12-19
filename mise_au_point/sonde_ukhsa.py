"""Sonde (2026-12-19, exception UKHSA accordée à 18 h 47) : forme des réponses de l'API des alertes santé-météo.
Quatre requêtes espacées. À retirer après lecture."""
import json
import sys
import time

import httpx

sys.path.insert(0, ".")
import politesse  # noqa: E402

with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60) as c:
    for u in ("https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/cold",
              "https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/cold/E12000007",
              "https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/heat",
              "https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/cold?page=2"):
        print("\n==", u, "autorisé" if politesse.autorise(c, u) else "REFUSÉ")
        if not politesse.autorise(c, u):
            continue
        r = c.get(u)
        print(r.status_code, r.headers.get("content-type"))
        try:
            print(json.dumps(r.json(), ensure_ascii=False)[:1800])
        except Exception:
            print(r.text[:400])
        time.sleep(10)
