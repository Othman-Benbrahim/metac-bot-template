"""Sonde des API de la réserve de sources (lot 1) : formats et réponses, quelques lignes seulement, rien d'écrit."""
import json
import httpx
import politesse

URLS = {
 "cftc": "https://publicreporting.cftc.gov/resource/6dca-aqww.json?$limit=2&$order=report_date_as_yyyy_mm_dd%20DESC&cftc_contract_market_code=067651",
 "elia_catalogue": "https://opendata.elia.be/api/explore/v2.1/catalog/datasets?where=search(%22load%22)&limit=8&select=dataset_id,metas.default.title",
 "energinet": "https://api.energidataservice.dk/dataset/Elspotprices?limit=2&filter=%7B%22PriceArea%22:[%22DK1%22]%7D",
 "openalex": "https://api.openalex.org/works?filter=publication_year:2025&group_by=publication_year&per_page=1",
 "cfpb": "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/trends?lens=overview&trend_interval=month&date_received_min=2025-01-01",
 "lichess": "https://database.lichess.org/",
 "ioda": "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/UA?from=1733000000&until=1733100000&datasource=bgp",
 "maddison": "https://www.rug.nl/ggdc/historicaldevelopment/maddison/",
}
with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=60) as c:
    for k, u in URLS.items():
        try:
            ok = politesse.autorise(c, u)
            r = c.get(u) if ok else None
            print(f"== {k} robots={ok} HTTP={r.status_code if r else '-'} type={r.headers.get('content-type','')[:40] if r else ''}")
            if r is not None:
                print("  ", r.text[:600].replace("\n", " "))
        except Exception as e:
            print(f"== {k} erreur {type(e).__name__}: {str(e)[:200]}")
