"""Sonde des sources de la famille 1 des questions numériques (hydrologie, climat), décision de l'auteur du 2026-11-30.

Lecture seule : statut, type, taille et premières lignes de chaque adresse candidate, pour écrire ensuite les lecteurs
sur le format réel. robots.txt respecté ; rien n'est enregistré.

    python mise_au_point/sonde_famille1.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import politesse

CANDIDATS = {
    "usgs_gsl_catalogue": "https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=10010000,10010100&seriesCatalogOutput=true&outputDataTypeCd=dv",
    "usgs_gsl_dv_62614": "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=10010000,10010100&parameterCd=62614&startDT=2026-10-01",
    "usgs_gsl_nouveau": "https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily/items?f=json&monitoring_location_id=USGS-10010000&time=2026-10-01/..&limit=20",
    "cdec_8si_page": "https://cdec.water.ca.gov/cdecapp/precipapp/get8SIPrecipIndex.action",
    "cdec_8si_csv": "https://cdec.water.ca.gov/dynamicapp/req/CSVDataServlet?Stations=8SI&SensorNums=2&dur_code=D&Start=2026-10-01&End=2026-11-29",
    "cdec_bym_csv": "https://cdec.water.ca.gov/dynamicapp/req/CSVDataServlet?Stations=BYM&SensorNums=2&dur_code=D&Start=2026-10-01&End=2026-11-29",
    "gml_sum_liste": "https://gml.noaa.gov/aftp/data/meteorology/in-situ/sum/",
    "gml_sum_readme": "https://gml.noaa.gov/aftp/data/meteorology/in-situ/README",
    "suisse_numerique_items": "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.bafu.trockenheitsdaten-numerisch/items",
    "suisse_indice_items": "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.bafu.trockenheitsindex/items",
}


# 2026-11-30 (osint-globe, décision de l'auteur à 12 h 13) : cours officiels absents de DBnomics
CHANGES = {
    "cbr_usd_dynamique": "https://www.cbr.ru/scripts/XML_dynamic.asp?date_req1=01/11/2026&date_req2=29/11/2026&VAL_NM_RQ=R01235",
    "cbr_jour": "https://www.cbr.ru/scripts/XML_daily.asp",
    "nbu_jour": "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode=USD&json",
    "nbu_periode": "https://bank.gov.ua/NBU_Exchange/exchange_site?start=20261101&end=20261129&valcode=usd&sort=exchangedate&order=asc&json",
}


# 2026-11-30, 13 h 30 (décision de l'auteur : élargir les sources avant les questions) : sources exotiques
EXOTIQUES = {
    "ransomware_recents": "https://api.ransomware.live/v2/recentvictims",
    "ransomware_pays": "https://api.ransomware.live/v2/countryvictims/US",
    "ransomware_v1": "https://api.ransomware.live/recentvictims",
    "epss": "https://api.first.org/data/v1/epss?cve=CVE-2024-3400",
    "epss_haut": "https://api.first.org/data/v1/epss?epss-gt=0.95&limit=5",
    "swpc_kp": "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
    "swpc_kp_prevu": "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json",
    "swpc_alertes": "https://services.swpc.noaa.gov/products/alerts.json",
    "openfec_candidats": "https://api.open.fec.gov/v1/candidates/search/?q=Newsom&api_key=DEMO_KEY&per_page=3",
    "openfec_totaux": "https://api.open.fec.gov/v1/candidates/totals/?q=Newsom&api_key=DEMO_KEY&per_page=3&election_year=2028",
    "tzevaadom_historique": "https://api.tzevaadom.co.il/alerts-history",
    "oref_historique": "https://www.oref.org.il/warningMessages/alert/History/AlertsHistory.json",
    "alerts_in_ua_public": "https://alerts.com.ua/api/states",
    "unhcr_ukraine_situation": "https://data.unhcr.org/en/situations/ukraine",
    "unhcr_ukraine_api": "https://data.unhcr.org/population/get/sublocation?widget_id=283559&sv_id=54&population_group=5460",
    "bonbast": "https://www.bonbast.com/",
    "rbi_dbie": "https://data.rbi.org.in/DBIE/",
    "pboc_lpr": "https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/3876551/index.html",
    "lokdhaba": "https://lokdhaba.ashoka.edu.in/",
    "eci_resultats": "https://results.eci.gov.in/",
    "izbirkom": "http://www.izbirkom.ru/",
}


def resume(r: httpx.Response) -> str:
    t = r.headers.get("content-type", "")
    if "json" in t:
        try:
            d = r.json()
            if isinstance(d, dict) and "features" in d:
                out = [f"features: {len(d['features'])}"]
                for f in d["features"][:6]:
                    out.append(f"  id={f.get('id')} props={json.dumps(f.get('properties', {}), ensure_ascii=False)[:250]}")
                    for k, a in (f.get("assets") or {}).items():
                        out.append(f"    asset {k}: {a.get('href')} ({a.get('type')})")
                return "\n".join(out)
            return json.dumps(d, ensure_ascii=False)[:1500]
        except ValueError:
            pass
    lignes = r.text.splitlines()
    return "\n".join(l[:300] for l in lignes[:25]) + (f"\n… ({len(lignes)} lignes)" if len(lignes) > 25 else "")


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        cibles = CHANGES if "--changes" in sys.argv else EXOTIQUES if "--exotiques" in sys.argv else CANDIDATS
        for nom, url in cibles.items():
            print(f"\n===== {nom}\n{url}", flush=True)
            if not politesse.autorise(c, url):
                print("REFUSÉ par robots.txt")
                continue
            try:
                r = c.get(url)
                print(f"statut {r.status_code} · {r.headers.get('content-type', '')} · {len(r.content)} octets")
                print(resume(r))
            except Exception as e:
                print(f"erreur : {type(e).__name__} {e}"[:300])
            time.sleep(2)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
