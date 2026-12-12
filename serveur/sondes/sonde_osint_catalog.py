"""Sonde des sources repérées dans osint-catalog (2026-12-12) : Crowd Counting Consortium (Dataverse de Harvard), portail
« War & Sanctions » du GUR, liste britannique des sanctions. robots.txt, formats ; quelques lignes, rien d'écrit."""
import json

import httpx
import politesse

URLS = {
    "ccc_dataverse": "https://dataverse.harvard.edu/api/dataverses/crowdcountingconsortium/contents",
    "ccc_recherche": "https://dataverse.harvard.edu/api/search?q=crowd%20counting%20consortium&type=dataset&per_page=5",
    "gur_portail": "https://war-sanctions.gur.gov.ua/en/transport/ships",
    "uk_sanctions_page": "https://www.gov.uk/government/publications/the-uk-sanctions-list",
    "uk_sanctions_api": "https://www.gov.uk/api/content/government/publications/the-uk-sanctions-list",
}
with httpx.Client(headers={"User-Agent": politesse.UA, "Accept": "application/json, text/html;q=0.8"},
                  follow_redirects=True, timeout=60) as c:
    for k, u in URLS.items():
        try:
            ok = politesse.autorise(c, u)
            r = c.get(u) if ok else None
            print(f"== {k} robots={ok} HTTP={r.status_code if r is not None else '-'}")
            if r is not None:
                t = r.text
                if k == "uk_sanctions_api":
                    d = r.json()
                    t = json.dumps([(a.get("title"), a.get("url")) for a in d.get("details", {}).get("attachments", [])][:8])
                print("  ", t[:1500].replace("\n", " "))
        except Exception as e:
            print(f"== {k} erreur {type(e).__name__}: {str(e)[:200]}")
