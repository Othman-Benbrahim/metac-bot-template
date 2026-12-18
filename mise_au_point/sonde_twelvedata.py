"""Sonde : pourquoi Twelve Data ne rend pas XAG/USD (banc fourchettes-familles du 17/12, famille métaux « non conclue »).
Affiche seulement le statut, le code et le message de l'API (jamais la clé), pour quelques symboles. Aucun calcul."""
import os
import time

import httpx

URL = "https://api.twelvedata.com/time_series"
cle = os.environ.get("TWELVEDATA_API_KEY", "")
for s in ("XAU/USD", "XAG/USD", "XAG/EUR", "SLV"):
    try:
        r = httpx.get(URL, params={"symbol": s, "interval": "1day", "start_date": "2016-06-01", "outputsize": 5000,
                                   "order": "ASC", "adjust": "none", "apikey": cle}, timeout=60)
        d = r.json()
        msg = str(d.get("message", ""))[:200].replace(cle, "***") if cle else str(d.get("message", ""))[:200]
        print(s, "| http", r.status_code, "| statut", d.get("status"), "| code", d.get("code"), "| valeurs",
              len(d.get("values") or []), "| message", msg)
    except Exception as e:
        print(s, "| exception", type(e).__name__)
    time.sleep(10)
