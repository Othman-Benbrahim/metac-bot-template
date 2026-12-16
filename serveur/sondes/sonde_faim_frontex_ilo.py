"""Sonde (accord de l'auteur, 2026-12-16, 3 h 09) : accès à WFP HungerMap, Frontex et ILOSTAT.
robots.txt brut, puis quelques adresses seulement si robots.txt les autorise. Rien d'écrit, rien de gardé."""
import re

import httpx
import politesse

BASES = ["https://hungermap.wfp.org", "https://api.hungermapdata.org", "https://www.frontex.europa.eu",
         "https://ilostat.ilo.org", "https://rplumber.ilo.org", "https://sdmx.ilo.org"]

ESSAIS = [
    ("hungermap_accueil", "https://hungermap.wfp.org/", "liens"),
    ("hungermap_swagger", "https://api.hungermapdata.org/swagger/", "texte"),
    ("hungermap_pays", "https://api.hungermapdata.org/v2/info/country", "texte"),
    ("hungermap_fcs", "https://api.hungermapdata.org/v1/foodsecurity/country", "texte"),
    ("frontex_carte", "https://www.frontex.europa.eu/what-we-do/monitoring-risk-analysis/migratory-map/", "liens"),
    ("ilostat_rplumber", "https://rplumber.ilo.org/data/indicator/?id=UNE_DEAP_SEX_AGE_RT_A&ref_area=FRA&format=.csv", "texte"),
    ("ilostat_sdmx", "https://sdmx.ilo.org/rest/dataflow/ILO", "texte"),
    ("ilostat_licence", "https://ilostat.ilo.org/about/terms-of-use/", "licence"),
    ("frontex_mentions", "https://www.frontex.europa.eu/legal-notice/", "licence"),
]

FICHIER = re.compile(r'href="([^"]+\.(?:xlsx|xls|csv|zip|json))"', re.I)
MOTS = re.compile(r"[^.]{0,200}(licen[cs]e|reuse|réutilis|commercial|attribution|CC BY|copyright)[^.]{0,200}\.", re.I)


def extrait(r, mode):
    if mode == "liens":
        return " ".join(sorted(set(FICHIER.findall(r.text)))[:25]) or r.text[:600]
    if mode == "licence":
        texte = re.sub(r"<[^>]+>", " ", r.text)
        return " | ".join(m.group(0).strip() for m in MOTS.finditer(texte))[:2500]
    return r.text[:700]


with httpx.Client(headers={"User-Agent": politesse.UA, "Accept": "application/json, text/html;q=0.8, */*;q=0.5"},
                  follow_redirects=True, timeout=60) as c:
    for b in BASES:
        try:
            r = c.get(b + "/robots.txt")
            print(f"== robots {b} HTTP={r.status_code}")
            if r.status_code < 400:
                print("   " + " / ".join(l.strip() for l in r.text.splitlines() if l.strip())[:900])
        except Exception as e:
            print(f"== robots {b} erreur {type(e).__name__}: {str(e)[:150]}")
    for nom, url, mode in ESSAIS:
        try:
            if not politesse.autorise(c, url):
                print(f"== {nom} robots refuse"); continue
            r = c.get(url)
            print(f"== {nom} HTTP={r.status_code} type={r.headers.get('content-type')}")
            print("   " + extrait(r, mode).replace("\n", " "))
        except Exception as e:
            print(f"== {nom} erreur {type(e).__name__}: {str(e)[:200]}")
