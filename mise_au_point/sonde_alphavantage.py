"""Sonde : l'argent (XAG) est-il gratuit chez Alpha Vantage (GOLD_SILVER_HISTORY, quotidien) ? Affiche le nombre de
points, la première et la dernière date, ou le message de l'API ; jamais la clé. Aucune écriture."""
import json
import os
import urllib.robotparser

import httpx

cle = os.environ.get("ALPHAVANTAGE_API_KEY", "")
print("clé présente :", bool(cle))
rr = httpx.get("https://www.alphavantage.co/robots.txt", timeout=30, follow_redirects=True)
print("robots.txt : http", rr.status_code, "|", rr.text[:400].replace("\n", " / "))
rp = urllib.robotparser.RobotFileParser("https://www.alphavantage.co/robots.txt")
try:
    rp.read()
    ok = rp.can_fetch("alphabet-situationnel", "https://www.alphavantage.co/query")
except Exception as e:
    print("robots.txt illisible :", type(e).__name__)
    ok = False
print("robots.txt autorise /query :", ok)
if not ok:                                   # règle du projet : un refus du robots.txt arrête tout, aucun appel
    raise SystemExit(0)
r = httpx.get("https://www.alphavantage.co/query", timeout=60,
              params={"function": "GOLD_SILVER_HISTORY", "symbol": "XAG", "interval": "daily", "apikey": cle})
print("http", r.status_code)
try:
    d = r.json()
except ValueError:
    print("réponse non JSON")
    raise SystemExit(0)
cles = list(d)
print("clés :", cles[:6])
data = d.get("data") if isinstance(d.get("data"), list) else None
if data:
    dates = sorted(str(x.get("date")) for x in data)
    print("points :", len(data), "| première :", dates[0], "| dernière :", dates[-1], "| exemple :",
          {k: v for k, v in data[0].items()})
else:
    msg = json.dumps(d, ensure_ascii=False)[:300]
    print("message :", msg.replace(cle, "***") if cle else msg)
