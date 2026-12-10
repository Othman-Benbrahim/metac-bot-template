"""Sonde de Bluesky avant tout collecteur (2026-12-10, demande de l'auteur à 11 h 52 : « une veille Bluesky si c'est
possible »). Rien n'est écrit dans le dépôt ; le journal du passage ne contient que des codes, des comptes et des
heures, jamais le texte d'un message.

Vérifie, avec une pause de 2 secondes et une quinzaine de requêtes au plus :
1. robots.txt de bsky.app et de public.api.bsky.app (on s'arrête si l'accès est interdit) ;
2. l'API publique sans compte : profil et fil d'un compte (getAuthorFeed), recherche de messages (searchPosts : on la
   dit parfois refusée sans compte, code 403, pour alléger la charge) ;
3. le volume : nombre de messages trouvés sur les 24 dernières heures pour quelques mots (pagination limitée) ;
4. Jetstream (flux public de tous les messages, sans compte) : connexion de 15 secondes, messages reçus par seconde.

    uv run --with websockets==13.1 python sonde_bluesky.py
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx

import politesse

API = "https://public.api.bsky.app/xrpc/"
COMPTES = ["bsky.app", "reuters.com", "apnews.com"]
MOTS = ["Ukraine", "Hormuz", "Reko Diq"]
JETSTREAM = "wss://jetstream2.us-east.bsky.network/subscribe?wantedCollections=app.bsky.feed.post"


def appel(c: httpx.Client, methode: str, **p) -> tuple[int, dict]:
    time.sleep(2)
    try:
        r = c.get(API + methode, params=p, headers={"User-Agent": politesse.UA}, timeout=20)
        return r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json") else {})
    except Exception as e:
        print(f"  {methode} : {type(e).__name__}")
        return 0, {}


def robots(c: httpx.Client) -> bool:
    ok = True
    for base in ("https://bsky.app", "https://public.api.bsky.app"):
        try:
            r = c.get(base + "/robots.txt", headers={"User-Agent": politesse.UA}, timeout=20)
            lignes = [l for l in r.text.splitlines() if l.strip() and not l.startswith("#")][:12]
            print(f"robots.txt {base} : HTTP {r.status_code}, {len(r.text)} octets")
            for l in lignes:
                print("   ", l[:100])
        except Exception as e:
            print(f"robots.txt {base} : {type(e).__name__}")
        permis = politesse.autorise(c, base + "/xrpc/app.bsky.feed.getAuthorFeed")
        print(f"  accès permis aux programmes : {permis}")
        ok = ok and permis
    return ok


def comptes(c: httpx.Client) -> None:
    for a in COMPTES:
        code, d = appel(c, "app.bsky.actor.getProfile", actor=a)
        print(f"profil {a} : HTTP {code}, abonnés {d.get('followersCount')}, messages {d.get('postsCount')}")
        code, d = appel(c, "app.bsky.feed.getAuthorFeed", actor=a, limit=30)
        fil = d.get("feed") or []
        heures = sorted(x["post"].get("indexedAt", "") for x in fil if x.get("post"))
        relais = sum(1 for x in fil if (x.get("reason") or {}).get("$type", "").endswith("reasonRepost"))
        liens = Counter()
        for x in fil:
            emb = ((x.get("post") or {}).get("embed") or {}).get("external") or {}
            if emb.get("uri"):
                liens[httpx.URL(emb["uri"]).host] += 1
        print(f"  fil : HTTP {code}, {len(fil)} messages ({relais} relais), du {heures[0][:16] if heures else '-'} "
              f"au {heures[-1][:16] if heures else '-'} ; sites liés : {dict(liens.most_common(4))}")


def recherche(c: httpx.Client) -> None:
    depuis = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for m in MOTS:
        total, curseur, code, pages = 0, None, 0, 0
        while pages < 4:
            p = {"q": m, "limit": 100, "since": depuis, "sort": "latest"}
            if curseur:
                p["cursor"] = curseur
            code, d = appel(c, "app.bsky.feed.searchPosts", **p)
            pages += 1
            total += len(d.get("posts") or [])
            curseur = d.get("cursor")
            if code != 200 or not curseur:
                break
        print(f"recherche « {m} » sur 24 h : HTTP {code}, {total} messages en {pages} page(s)"
              f"{' (plus de 400 : borne de la sonde)' if curseur and code == 200 else ''} ; "
              f"total annoncé : {d.get('hitsTotal')}")


def jetstream() -> None:
    try:
        import asyncio

        import websockets
    except ImportError:
        print("Jetstream : bibliothèque websockets absente")
        return

    async def ecouter():
        n, langues = 0, Counter()
        async with websockets.connect(JETSTREAM, open_timeout=20, user_agent_header=politesse.UA) as ws:
            fin = time.monotonic() + 15
            while time.monotonic() < fin:
                try:
                    e = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                except asyncio.TimeoutError:
                    break
                if (e.get("commit") or {}).get("operation") == "create":
                    n += 1
                    for l in ((e["commit"].get("record") or {}).get("langs") or [])[:1]:
                        langues[l] += 1
        return n, langues
    try:
        n, langues = asyncio.run(ecouter())
        print(f"Jetstream : {n} messages nouveaux en 15 s (≈ {n / 15:.0f} par seconde) ; langues : "
              f"{dict(langues.most_common(6))}")
    except Exception as e:
        print(f"Jetstream : {type(e).__name__}: {str(e)[:120]}")


def principal() -> int:
    with httpx.Client(follow_redirects=True) as c:
        if not robots(c):
            print("ARRÊT : robots.txt refuse l'accès aux programmes")
            return 0
        comptes(c)
        recherche(c)
    jetstream()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
