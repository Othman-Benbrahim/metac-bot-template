"""Prototype d'index propre (preenregistrements/index-prototype.md, 2026-12-02).

    python index_prototype.py collecter   # flux RSS/Atom et plans de site d'actualité des sources ouvertes (réseau)
    python index_prototype.py keenable    # 5 premiers résultats Keenable pour chaque requête (réseau)
Sorties : registre/index-prototype/titres.jsonl (titre, adresse, date, domaine, langue ; jamais le texte),
          registre/index-prototype/keenable.json.
Les requêtes (registre/index-prototype/requetes.json) sont tirées avant, hors réseau.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

D = Path("registre/index-prototype")
TITRES = D / "titres.jsonl"
AGENT = "alphabet-bot (recherche ; titres et dates seulement)"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def lire_flux(xml: bytes, domaine: str) -> list[dict]:
    """Titre, adresse, date et langue de chaque entrée d'un flux RSS/Atom ou d'un plan de site d'actualité.
    Le résumé et le texte ne sont jamais gardés."""
    out = []
    try:
        racine = ET.fromstring(xml)
    except ET.ParseError:
        return out
    langue_flux = None
    for el in racine.iter():
        if _local(el.tag) == "language" and el.text:
            langue_flux = el.text.strip()[:5]
            break
    for el in racine.iter():
        nom = _local(el.tag)
        if nom not in ("item", "entry", "url"):
            continue
        titre = url = date = langue = None
        for f in el.iter():
            n = _local(f.tag)
            if n == "title" and f.text and not titre:
                titre = f.text.strip()
            elif n == "link" and not url:
                url = (f.text or "").strip() or f.attrib.get("href")
            elif n == "loc" and not url:
                url = (f.text or "").strip()
            elif n in ("pubdate", "published", "updated", "publication_date", "date") and f.text and not date:
                date = f.text.strip()
            elif n == "language" and f.text:
                langue = f.text.strip()[:5]
        if titre and url and url.startswith("http"):
            out.append({"titre": re.sub(r"\s+", " ", titre)[:300], "url": url, "date": _date(date),
                        "domaine": domaine, "langue": langue or langue_flux})
    return out


def _date(s: str | None) -> str | None:
    if not s:
        return None
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d"):
        try:
            return datetime.strptime(s.replace("Z", "+0000") if fmt == "%Y-%m-%dT%H:%M:%S%z" else s, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.search(r"(20\d\d-\d\d-\d\d)", s)
    return m.group(1) if m else None


def collecter() -> int:
    sites = json.loads(Path("registre/sources/acces.json").read_text(encoding="utf-8"))["sites"]
    cibles = []
    for s in sites:
        if s.get("etat") != "ouvert":
            continue
        for u in s.get("flux") or []:
            cibles.append((s["domaine"], u))
        if s.get("plan_actualite"):
            for u in s.get("plans_de_site") or []:
                cibles.append((s["domaine"], u))
    import random
    random.shuffle(cibles)          # passage limité dans le temps : ordre tiré au hasard pour ne pas lire toujours les mêmes
    D.mkdir(parents=True, exist_ok=True)
    vus = set()
    if TITRES.exists():
        vus = {json.loads(l)["url"] for l in TITRES.read_text(encoding="utf-8").splitlines() if l.strip()}
    robots: dict[str, RobotFileParser | None] = {}
    ajoutes = refus = erreurs = 0
    debut = time.time()
    with httpx.Client(timeout=20, headers={"User-Agent": AGENT}, follow_redirects=True) as c, \
            TITRES.open("a", encoding="utf-8") as f:
        for domaine, u in cibles:
            if time.time() - debut > int(os.environ.get("COLLECTE_MINUTES") or 100) * 60:
                print("Temps écoulé : arrêt propre (le reste au prochain passage)."); break
            hote = f"{urlparse(u).scheme}://{urlparse(u).netloc}"
            if hote not in robots:
                rp = RobotFileParser()
                try:
                    r = c.get(hote + "/robots.txt")
                    if r.status_code in (401, 403):
                        rp = None                      # refus : on n'insiste pas
                    elif r.status_code == 200:
                        rp.parse(r.text.splitlines())
                    else:
                        rp.parse([])
                except Exception:
                    rp = None
                robots[hote] = rp
            rp = robots[hote]
            if rp is None or not rp.can_fetch(AGENT, u):
                refus += 1
                continue
            try:
                r = c.get(u)
                time.sleep(1)
                if r.status_code != 200:
                    erreurs += 1
                    continue
                for x in lire_flux(r.content, domaine):
                    if x["url"] not in vus:
                        vus.add(x["url"])
                        f.write(json.dumps({**x, "collecte_le": datetime.now(timezone.utc).date().isoformat()},
                                           ensure_ascii=False) + "\n")
                        ajoutes += 1
            except Exception:
                erreurs += 1
    print(f"{len(cibles)} flux ou plans ; {ajoutes} titres ajoutés ; {refus} refusés par robots.txt ; {erreurs} erreurs ;"
          f" index : {len(vus)} titres")
    return 0


async def keenable_tout(requetes: str = "requetes.json", sortie: str = "keenable.json") -> int:
    import alphabet_recherche as ar
    Q = json.loads((D / requetes).read_text(encoding="utf-8"))["requetes"]
    out = {}
    for q in Q:
        try:
            texte = await ar.keenable(q["requete"])
        except Exception as e:
            out[q["id"]] = {"erreur": type(e).__name__}
            continue
        res = []
        for bloc in texte.split("\n\n"):
            m = re.search(r"https?://\S+", bloc)
            if m:
                tete = bloc.split("\n", 1)[0]            # « [date] titre — adresse » ; jamais l'extrait (règle)
                res.append({"ligne": tete[:400], "url": m.group(0).rstrip(").,")})
        out[q["id"]] = {"resultats": res[:5]}
        await asyncio.sleep(1)
    (D / sortie).write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(out)} requêtes Keenable")
    return 0


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "collecter":
        raise SystemExit(collecter())
    if mode == "keenable_v3":                       # banc index v3 (preenregistrements/index-v3.md)
        raise SystemExit(asyncio.run(keenable_tout("v3/requetes.json", "v3/keenable.json")))
    raise SystemExit(asyncio.run(keenable_tout()))
