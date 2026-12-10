"""Sonde avant collecteurs (2026-12-10, accord de l'auteur à 19 h 59) : deux sources nouvelles pour le moteur.
Rien n'est écrit dans le dépôt ; le journal ne contient que des codes, des comptes et des noms de sites.

1. Portail « Current events » de Wikipédia (en) : la page du jour liste, rubrique par rubrique, les événements
   marquants, chacun avec un lien vers une source de presse. robots.txt de en.wikipedia.org vérifié pour l'API
   (/w/api.php) et pour la page (/wiki/) ; on compte événements, liens de presse et sites.
2. ClinicalTrials.gov, API v2 (sans clé) : robots.txt, essais dont la fin principale tombe dans les 60 prochains jours,
   phase 3, et champs utiles (dates, promoteur, médicament).

    uv run python -u sonde_evenements.py
"""
from __future__ import annotations

import re
import sys
import time
from collections import Counter
from datetime import date, timedelta
from urllib.parse import urlparse

import httpx

import politesse

WIKI = "https://en.wikipedia.org"
CT = "https://clinicaltrials.gov"


def robots(c, base: str, chemins: list[str]) -> dict:
    try:
        r = c.get(base + "/robots.txt", headers={"User-Agent": politesse.UA}, timeout=20)
        print(f"robots.txt {base} : HTTP {r.status_code}, {len(r.text)} octets")
    except Exception as e:
        print(f"robots.txt {base} : {type(e).__name__}")
    out = {ch: politesse.autorise(c, base + ch) for ch in chemins}
    for ch, ok in out.items():
        print(f"  {ch} permis : {ok}")
    return out


def wikipedia(c) -> None:
    print("=== Wikipédia, Current events")
    ok = robots(c, WIKI, ["/w/api.php", "/wiki/Portal:Current_events"])
    for j in (date.today() - timedelta(days=1), date.today() - timedelta(days=2)):
        page = f"Portal:Current_events/{j.year}_{j.strftime('%B')}_{j.day}"
        html = None
        if ok["/w/api.php"]:
            time.sleep(2)
            r = c.get(WIKI + "/w/api.php", params={"action": "parse", "page": page, "prop": "text", "format": "json",
                                                   "formatversion": 2}, headers={"User-Agent": politesse.UA}, timeout=30)
            print(f"{page} par l'API : HTTP {r.status_code}")
            if r.status_code == 200:
                html = (r.json().get("parse") or {}).get("text")
        if html is None and ok["/wiki/Portal:Current_events"]:
            time.sleep(2)
            r = c.get(f"{WIKI}/wiki/{page}", headers={"User-Agent": politesse.UA}, timeout=30)
            print(f"{page} par la page : HTTP {r.status_code}")
            html = r.text if r.status_code == 200 else None
        if not html:
            continue
        items = re.findall(r"<li>(.*?)</li>", html, re.S)
        externes = re.findall(r'class="external[^"]*"[^>]*href="(https?://[^"]+)"|href="(https?://[^"]+)"[^>]*class="external', html)
        sites = Counter(urlparse(a or b).netloc.replace("www.", "") for a, b in externes)
        rubriques = re.findall(r'<div[^>]*role="heading"[^>]*>(?:<b>)?([^<]+)', html) or re.findall(r"<b>([A-Z][a-z]+(?: [a-z]+)*)</b>", html)
        print(f"  {len(items)} éléments de liste, {len(externes)} liens externes, {len(sites)} sites ; rubriques : "
              f"{sorted(set(rubriques))[:10]}")
        print(f"  sites les plus cités : {dict(sites.most_common(12))}")


def clinicaltrials(c) -> None:
    print("=== ClinicalTrials.gov, API v2")
    ok = robots(c, CT, ["/api/v2/studies"])
    if not ok["/api/v2/studies"]:
        print("ARRÊT : robots.txt refuse l'API")
        return
    debut, fin = date.today().isoformat(), (date.today() + timedelta(days=60)).isoformat()
    time.sleep(2)
    r = c.get(CT + "/api/v2/studies", headers={"User-Agent": politesse.UA}, timeout=30, params={
        "query.term": f"AREA[PrimaryCompletionDate]RANGE[{debut},{fin}] AND AREA[Phase]PHASE3",
        "fields": "NCTId,BriefTitle,OverallStatus,Phase,PrimaryCompletionDate,LeadSponsorName,InterventionName",
        "pageSize": 100, "countTotal": "true"})
    print(f"phase 3, fin principale d'ici 60 jours : HTTP {r.status_code}")
    if r.status_code != 200:
        print(r.text[:200])
        return
    d = r.json()
    etudes = d.get("studies") or []
    print(f"  total annoncé : {d.get('totalCount')} ; lus : {len(etudes)}")
    promoteurs = Counter(((e.get("protocolSection") or {}).get("sponsorCollaboratorsModule") or {})
                         .get("leadSponsor", {}).get("name", "?") for e in etudes)
    statuts = Counter(((e.get("protocolSection") or {}).get("statusModule") or {}).get("overallStatus", "?") for e in etudes)
    print(f"  statuts : {dict(statuts)}")
    print(f"  promoteurs les plus présents : {dict(promoteurs.most_common(8))}")


def principal() -> int:
    with httpx.Client(follow_redirects=True) as c:
        wikipedia(c)
        clinicaltrials(c)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
