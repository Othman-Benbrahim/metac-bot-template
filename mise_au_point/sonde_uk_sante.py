"""Sonde (2026-12-19, « Branche ce que tu peux ») : API des alertes santé-météo de l'UKHSA et cas de maladies animales
de gov.uk (grippe aviaire). robots.txt lu d'abord ; quelques requêtes espacées. À retirer après lecture."""
import json
import time

import httpx

import sys
sys.path.insert(0, ".")
import politesse  # noqa: E402

URLS = ["https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/cold",
        "https://api.ukhsa-dashboard.data.gov.uk/alerts/v1/cold/E12000007",
        "https://www.gov.uk/api/search.json?filter_format=animal_disease_case&count=3&fields=title,public_timestamp,description,link",
        "https://www.gov.uk/api/search.json?filter_format=animal_disease_case&count=0&facet_disease_type=20&facet_disease_status=10&facet_virus_strain=10",
        "https://www.gov.uk/api/content/animal-disease-cases-england"]
with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60) as c:
    for base in ("https://api.ukhsa-dashboard.data.gov.uk", "https://www.gov.uk"):
        r = c.get(base + "/robots.txt")
        print("robots", base, r.status_code, r.text[:600].replace("\n", " | "))
        time.sleep(3)
    for u in URLS:
        ok = politesse.autorise(c, u)
        print("\n==", u, "autorisé" if ok else "REFUSÉ par robots.txt")
        if not ok:
            continue
        r = c.get(u)
        print(r.status_code, r.headers.get("content-type"))
        try:
            d = r.json()
            s = json.dumps(d, ensure_ascii=False)
            print(s[:1500])
        except Exception:
            print(r.text[:500])
        time.sleep(3)
