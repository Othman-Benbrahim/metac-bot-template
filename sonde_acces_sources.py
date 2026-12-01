"""Étape 2 du moteur de faits (accord de l'auteur du 2026-12-01, 23 h 44) : que permet chaque site du registre ?

Pour chaque domaine de registre/sources/registre-sources.json (hors « exclu » et réseaux sociaux, au moins une
question ou trois citations) :
- lit robots.txt une fois, avec l'identité du bot (politesse.UA) ;
- note si NOTRE robot peut lire la page d'accueil et la page d'exemple relevée dans le registre ;
- note les plans de site déclarés (dont ceux d'actualité) ;
- note, pour information, si le site refuse les robots d'IA connus (GPTBot, ClaudeBot, CCBot, Google-Extended) ;
- si et seulement si robots.txt l'autorise, lit la page d'accueil pour y trouver les flux RSS/Atom déclarés
  (balises <link rel="alternate">). Rien d'autre n'est gardé de la page.
Un refus (robots.txt, 401, 403, 429) est noté tel quel, jamais contourné. Deux requêtes au plus par site.

    python sonde_acces_sources.py [--max N]
Sortie : registre/sources/acces.json
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.robotparser import RobotFileParser

import httpx

from politesse import UA

REGISTRE = Path("registre/sources/registre-sources.json")
SORTIE = Path("registre/sources/acces.json")
ROBOTS_IA = ("GPTBot", "ClaudeBot", "CCBot", "Google-Extended", "PerplexityBot")
LIEN_FLUX = re.compile(r"<link\b[^>]*>", re.I)


def analyser_robots(texte: str) -> RobotFileParser:
    rp = RobotFileParser()
    lignes = []
    for l in texte.splitlines():          # même nettoyage que politesse.autorise (groupes et « Disallow: » vides)
        l = l.split("#", 1)[0].strip()
        if l and l.lower().replace(" ", "") != "disallow:":
            lignes.append(l)
    rp.parse(lignes)
    return rp


def flux_declares(html: str, base: str) -> list[str]:
    out = []
    for balise in LIEN_FLUX.findall(html[:300_000]):
        b = balise.lower()
        if "alternate" in b and ("rss+xml" in b or "atom+xml" in b):
            m = re.search(r'href\s*=\s*["\']([^"\']+)["\']', balise, re.I)
            if m:
                h = m.group(1)
                out.append(h if h.startswith("http") else base.rstrip("/") + "/" + h.lstrip("/"))
    return list(dict.fromkeys(out))[:5]


async def sonder(client: httpx.AsyncClient, src: dict, sem: asyncio.Semaphore) -> dict:
    d = src["domaine"]
    base = f"https://{d}"
    r_ = {"domaine": d, "categorie": src["categorie"], "questions": src["questions_distinctes"]}
    async with sem:
        try:
            r = await client.get(base + "/robots.txt")
            r_["robots_statut"] = r.status_code
            if r.status_code in (401, 403, 429):
                r_["etat"] = f"refusé ({r.status_code} sur robots.txt)"
                return r_
            rp = analyser_robots(r.text) if r.status_code < 400 else None
        except Exception as e:
            r_["etat"] = f"injoignable ({type(e).__name__})"
            return r_
        ok = lambda ua, u: True if rp is None else rp.can_fetch(ua, u)
        r_["accueil_autorise"] = ok(UA, base + "/")
        ex = src.get("exemple") or ""
        r_["exemple_autorise"] = ok(UA, ex) if ex.split("/")[2:3] and d in ex else None
        r_["plans_de_site"] = list((rp.site_maps() or []) if rp else [])[:8]
        r_["plan_actualite"] = any("news" in s.lower() for s in r_["plans_de_site"])
        r_["refuse_robots_ia"] = [ua for ua in ROBOTS_IA if not ok(ua, base + "/")]
        if not r_["accueil_autorise"]:
            r_["etat"] = "robots.txt refuse notre robot"
            return r_
        try:
            await asyncio.sleep(1)
            h = await client.get(base + "/")
            r_["accueil_statut"] = h.status_code
            if h.status_code in (401, 403, 429):
                r_["etat"] = f"refusé ({h.status_code} sur l'accueil)"
                return r_
            r_["flux"] = flux_declares(h.text, str(h.url)) if h.status_code < 400 else []
            r_["etat"] = "ouvert"
        except Exception as e:
            r_["etat"] = f"accueil injoignable ({type(e).__name__})"
        return r_


async def principal(n_max: int) -> int:
    sources = json.loads(REGISTRE.read_text(encoding="utf-8"))["sources"]
    cibles = [s for s in sources if s["categorie"] not in ("exclu", "réseau social")
              and (s["questions_distinctes"] >= 1 or s["citations"] >= 3)][:n_max]
    print(f"{len(cibles)} domaines à sonder", flush=True)
    sem = asyncio.Semaphore(12)            # 12 sites différents à la fois ; jamais deux requêtes simultanées au même
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=20, follow_redirects=True) as client:
        res = await asyncio.gather(*(sonder(client, s, sem) for s in cibles))
    bilan: dict[str, int] = {}
    for r in res:
        k = r.get("etat", "?").split(" (")[0]
        bilan[k] = bilan.get(k, 0) + 1
    out = {"meta": {"sonde_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "agent": UA,
                    "domaines": len(res), "bilan": bilan,
                    "avec_flux": sum(1 for r in res if r.get("flux")),
                    "avec_plan_actualite": sum(1 for r in res if r.get("plan_actualite")),
                    "refusant_robots_ia": sum(1 for r in res if r.get("refuse_robots_ia"))},
           "sites": res}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["meta"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 100_000
    raise SystemExit(asyncio.run(principal(n)))
