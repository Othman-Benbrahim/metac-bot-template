"""Sonde des API de la réserve de sources (lot 2) : formats et réponses, quelques lignes seulement, rien d'écrit."""
import httpx
import politesse

URLS = {
 "elexon_demande": "https://data.elexon.co.uk/bmrs/api/v1/demand/outturn/daily?settlementDateFrom=2025-01-01&settlementDateTo=2025-01-03&format=json",
 "elexon_prix": "https://data.elexon.co.uk/bmrs/api/v1/balancing/pricing/market-index?from=2025-01-01T00:00Z&to=2025-01-01T03:00Z&format=json",
 "ons_bresil": "https://dados.ons.org.br/api/3/action/package_search?q=carga&rows=5",
 "datagouv_carburants": "https://www.data.gouv.fr/api/1/datasets/?q=prix%20carburants%20historique&page_size=3",
 "maddison_page": "https://www.rug.nl/ggdc/historicaldevelopment/maddison/releases/maddison-project-database-2023",
 "ons_uk": "https://api.beta.ons.gov.uk/v1/datasets?limit=3",
 "ssb_norvege": "https://data.ssb.no/api/v0/en/table/",
 "cbs_paysbas": "https://opendata.cbs.nl/ODataApi/odata/83131ENG/TypedDataSet?$top=2",
 "cso_irlande": "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/CPM01/JSON-stat/2.0/en",
 "bts_catalogue": "https://api.us.socrata.com/api/catalog/v1?domains=data.bts.gov&limit=5&order=page_views_total",
 "snotel": "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=1050:CO:SNTL&elements=WTEQ&duration=DAILY&beginDate=2025-01-01&endDate=2025-01-05",
 "cfpb_json": "https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/?size=0&date_received_min=2025-01-01&format=json",
 "canada_grains": "https://open.canada.ca/data/api/3/action/package_search?q=grain%20statistics%20weekly&rows=3",
 "eea_air": "https://eeadmz1-downloads-api-appservice.azurewebsites.net/ParquetFile/urls",
}
with httpx.Client(headers={"User-Agent": politesse.UA, "Accept": "application/json, text/html;q=0.8"},
                  follow_redirects=True, timeout=60) as c:
    for k, u in URLS.items():
        try:
            ok = politesse.autorise(c, u)
            r = c.get(u) if ok else None
            print(f"== {k} robots={ok} HTTP={r.status_code if r else '-'} type={r.headers.get('content-type','')[:40] if r else ''}")
            if r is not None:
                t = r.text
                if k == "maddison_page":
                    import re
                    t = " ".join(sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|dta|csv|zip))"', t))))
                print("  ", t[:700].replace("\n", " "))
        except Exception as e:
            print(f"== {k} erreur {type(e).__name__}: {str(e)[:200]}")
