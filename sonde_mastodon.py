"""Sonde de Mastodon avant tout collecteur (2026-12-10, demande de l'auteur à 15 h 00 : « la même chose pour
Mastodon ? »). Rien n'est écrit dans le dépôt ; le journal ne contient que des codes, des comptes et des heures, jamais
le texte d'un message ni le nom d'un particulier.

Mastodon n'a pas de flux unique comme Bluesky : chaque serveur (« instance ») publie ce qu'il voit. On vérifie, sur
quelques grandes instances généralistes, francophones et de journalistes, avec 2 secondes entre requêtes :
1. robots.txt (arrêt pour l'instance si l'API est interdite) ;
2. /api/v2/instance : version, utilisateurs actifs du mois ;
3. le fil public local et fédéré, sans compte (souvent fermé depuis Mastodon 4.x : code 401 ou 422) ;
4. les liens en tendance (/api/v1/trends/links) : les articles qui circulent, avec le nombre de comptes qui les
   partagent — l'équivalent direct des « sites cités » ;
5. un fil de mot-dièse (/api/v1/timelines/tag/ukraine) ;
6. le fil d'un compte d'organisation, s'il existe (recherche par nom exact).

    uv run python sonde_mastodon.py
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from urllib.parse import urlparse

import httpx

import politesse

INSTANCES = ["mastodon.social", "mastodon.online", "mstdn.social", "mastodon.world", "piaille.fr", "mamot.fr",
             "journa.host", "newsie.social"]
COMPTES = {"mastodon.social": "AFP@mastodon.social", "newsie.social": "AP@newsie.social",
           "piaille.fr": "LeMonde@piaille.fr"}


def appel(c: httpx.Client, base: str, chemin: str, **p):
    time.sleep(2)
    try:
        r = c.get(f"https://{base}{chemin}", params=p, headers={"User-Agent": politesse.UA}, timeout=20)
        ct = r.headers.get("content-type", "")
        return r.status_code, (r.json() if ct.startswith("application/json") else None)
    except Exception as e:
        return f"{type(e).__name__}", None


def domaine(u: str) -> str:
    d = urlparse(u or "").netloc.lower()
    return d[4:] if d.startswith("www.") else d


def sonder(c: httpx.Client, base: str) -> None:
    print(f"\n=== {base}")
    try:
        r = c.get(f"https://{base}/robots.txt", headers={"User-Agent": politesse.UA}, timeout=20)
        lignes = [l for l in r.text.splitlines() if l.lower().startswith(("disallow", "user-agent", "allow"))][:8]
        print(f"robots.txt : HTTP {r.status_code} ; {lignes}")
    except Exception as e:
        print(f"robots.txt : {type(e).__name__}")
    if not politesse.autorise(c, f"https://{base}/api/v1/trends/links"):
        print("ARRÊT pour cette instance : robots.txt interdit l'API")
        return
    code, d = appel(c, base, "/api/v2/instance")
    if isinstance(d, dict):
        print(f"instance : HTTP {code}, version {d.get('version')}, actifs du mois "
              f"{(d.get('usage') or {}).get('users', {}).get('active_month')}")
    for nom, p in (("fil local", {"local": "true"}), ("fil fédéré", {})):
        code, d = appel(c, base, "/api/v1/timelines/public", limit=40, **p)
        n = len(d) if isinstance(d, list) else 0
        heures = sorted(x.get("created_at", "")[:16] for x in d) if isinstance(d, list) and d else []
        print(f"{nom} sans compte : HTTP {code}, {n} messages"
              + (f" du {heures[0]} au {heures[-1]}" if heures else ""))
    code, d = appel(c, base, "/api/v1/trends/links", limit=20)
    if isinstance(d, list):
        doms = Counter(domaine(x.get("url", "")) for x in d)
        comptes = [sum(int(h.get("accounts", 0)) for h in (x.get("history") or [])) for x in d]
        print(f"liens en tendance : HTTP {code}, {len(d)} liens ; comptes qui partagent (somme sur l'historique) : "
              f"{comptes[:10]} ; sites : {dict(doms.most_common(8))}")
    else:
        print(f"liens en tendance : HTTP {code}")
    code, d = appel(c, base, "/api/v1/timelines/tag/ukraine", limit=40)
    n = len(d) if isinstance(d, list) else 0
    heures = sorted(x.get("created_at", "")[:16] for x in d) if isinstance(d, list) and d else []
    print(f"mot-dièse #ukraine : HTTP {code}, {n} messages" + (f" du {heures[0]} au {heures[-1]}" if heures else ""))
    if base in COMPTES:
        code, d = appel(c, base, "/api/v1/accounts/lookup", acct=COMPTES[base])
        if isinstance(d, dict) and d.get("id"):
            print(f"compte {COMPTES[base]} : abonnés {d.get('followers_count')}, messages {d.get('statuses_count')}, "
                  f"robot {d.get('bot')}, découvrable {d.get('discoverable')}, noindex {d.get('noindex')}")
            code, f = appel(c, base, f"/api/v1/accounts/{d['id']}/statuses", limit=40)
            if isinstance(f, list):
                heures = sorted(x.get("created_at", "")[:16] for x in f)
                liens = Counter(domaine((x.get("card") or {}).get("url", "")) for x in f if x.get("card"))
                relais = sum(1 for x in f if x.get("reblog"))
                print(f"  fil : HTTP {code}, {len(f)} messages ({relais} relais) du {heures[0] if heures else '-'} au "
                      f"{heures[-1] if heures else '-'} ; sites liés : {dict(liens.most_common(4))}")
            else:
                print(f"  fil : HTTP {code}")
        else:
            print(f"compte {COMPTES[base]} : HTTP {code} (introuvable ou fermé)")
    code, _ = appel(c, base, "/api/v1/streaming/public")
    print(f"flux en direct (streaming) sans compte : HTTP {code}")


def principal() -> int:
    with httpx.Client(follow_redirects=True) as c:
        for base in INSTANCES:
            sonder(c, base)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
