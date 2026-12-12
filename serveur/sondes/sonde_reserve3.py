"""Sonde lot 2, deuxième passage : structure de CSO et recherche des bonnes tables (SSB, CBS, Maddison, SNOTEL,
data.gouv, Canada). Quelques lignes par source, rien d'écrit."""
import json
import re

import httpx
import politesse

def montrer(c, nom, url, f):
    try:
        ok = politesse.autorise(c, url)
        if not ok:
            print(f"== {nom} robots refuse"); return
        r = c.get(url)
        print(f"== {nom} HTTP={r.status_code}")
        print("  ", f(r)[:1500].replace("\n", " "))
    except Exception as e:
        print(f"== {nom} erreur {type(e).__name__}: {str(e)[:200]}")

def cso(r):
    js = r.json()
    out = [f"id={js.get('id')} size={js.get('size')} value={type(js.get('value')).__name__}"]
    for k in js.get("id", []):
        cat = js["dimension"][k]["category"]
        ix = cat.get("index")
        ix = list(ix)[:5] if ix else None
        out.append(f"{k}: index={type(cat.get('index')).__name__} {ix} label={list((cat.get('label') or {}).items())[:4]}")
    return " | ".join(out)

def ckan(r):
    return " || ".join(f"{p.get('name')}: " + ", ".join(f"{x.get('format')} {x.get('url')}" for x in p.get('resources', [])[:4])
                       for p in r.json().get("result", {}).get("results", [])[:4])

def liens(r):
    return " ".join(sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|xls|dta|csv|zip))"', r.text)))[:30])

def datagouv(r):
    return " || ".join(f"{d.get('title')}: " + ", ".join(f"{x.get('format')} {x.get('url')}" for x in d.get('resources', [])[:3])
                       for d in r.json().get("data", [])[:5])

with httpx.Client(headers={"User-Agent": politesse.UA, "Accept": "application/json, text/html;q=0.8"},
                  follow_redirects=True, timeout=60) as c:
    montrer(c, "cso", "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/CPM01/JSON-stat/2.0/en", cso)
    montrer(c, "ssb_recherche", "https://data.ssb.no/api/v0/en/table/?query=consumer%20price%20index", lambda r: json.dumps(r.json()[:6]))
    montrer(c, "cbs_cpi", "https://opendata.cbs.nl/ODataApi/odata/83131ENG/TableInfos", lambda r: r.text)
    montrer(c, "maddison_2023", "https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023?lang=en", liens)
    montrer(c, "maddison_dataverse", "https://dataverse.nl/api/search?q=maddison%20project%20database&type=dataset", lambda r: json.dumps([(i.get('name'), i.get('global_id')) for i in r.json().get('data', {}).get('items', [])[:5]]))
    montrer(c, "snotel_stations", "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?stationTriplets=*:CO:SNTL&returnForecastPointMetadata=false", lambda r: r.text[:800])
    montrer(c, "snotel_data", "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=663:CO:SNTL&elements=WTEQ&duration=DAILY&beginDate=2025-01-01&endDate=2025-01-05", lambda r: r.text[:800])
    montrer(c, "datagouv_carburants", "https://www.data.gouv.fr/api/1/datasets/?q=prix%20des%20carburants&page_size=5", datagouv)
    montrer(c, "canada_grains", "https://open.canada.ca/data/api/3/action/package_search?q=canadian%20grain%20commission%20grain%20statistics%20weekly&rows=4", ckan)
