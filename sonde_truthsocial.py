"""Sonde de Truth Social avant tout collecteur (2026-12-10, accord de l'auteur à 16 h 08 : « si c'est possible »).
Truth Social est bâti sur Mastodon ; on vérifie si son API répond comme celle d'une instance Mastodon, sans compte.
Rien n'est écrit ; le journal ne contient que des codes, des comptes et des heures, jamais le texte d'un message.
Comptes regardés : seulement des personnalités publiques et institutions (pas de particulier).

    uv run python sonde_truthsocial.py
"""
from __future__ import annotations

import sys
import time

import httpx

import politesse

BASE = "https://truthsocial.com"
COMPTES = ["realDonaldTrump", "WhiteHouse", "JDVance"]


def appel(c, chemin: str, **p):
    time.sleep(3)
    try:
        r = c.get(BASE + chemin, params=p, headers={"User-Agent": politesse.UA, "Accept": "application/json"}, timeout=20)
        ct = r.headers.get("content-type", "")
        serveur = r.headers.get("server", "")
        return r.status_code, (r.json() if ct.startswith("application/json") and r.status_code == 200 else None), serveur
    except Exception as e:
        return type(e).__name__, None, ""


def principal() -> int:
    with httpx.Client(follow_redirects=True) as c:
        try:
            r = c.get(BASE + "/robots.txt", headers={"User-Agent": politesse.UA}, timeout=20)
            lignes = [l for l in r.text.splitlines() if l.lower().startswith(("disallow", "user-agent", "allow"))][:15]
            print(f"robots.txt : HTTP {r.status_code} ; {lignes}")
        except Exception as e:
            print(f"robots.txt : {type(e).__name__}")
        permis = politesse.autorise(c, BASE + "/api/v1/instance")
        print(f"API permise à notre robot par robots.txt : {permis}")
        if not permis:
            print("ARRÊT")
            return 0
        code, d, srv = appel(c, "/api/v1/instance")
        print(f"instance : HTTP {code} (serveur {srv}) ; version {d.get('version') if d else '-'}")
        for chemin in ("/api/v1/trends", "/api/v1/trends/links", "/api/v1/timelines/public"):
            code, d, srv = appel(c, chemin, limit=10)
            print(f"{chemin} : HTTP {code} (serveur {srv}) ; {len(d) if isinstance(d, list) else 0} éléments")
        for a in COMPTES:
            code, d, srv = appel(c, "/api/v1/accounts/lookup", acct=a)
            if d and d.get("id"):
                print(f"compte {a} : abonnés {d.get('followers_count')}, messages {d.get('statuses_count')}")
                code, f, srv = appel(c, f"/api/v1/accounts/{d['id']}/statuses", limit=20, exclude_replies="true")
                if isinstance(f, list):
                    heures = sorted(x.get("created_at", "")[:16] for x in f)
                    print(f"  fil : HTTP {code}, {len(f)} messages du {heures[0] if heures else '-'} au "
                          f"{heures[-1] if heures else '-'} ; relais {sum(1 for x in f if x.get('reblog'))}")
                else:
                    print(f"  fil : HTTP {code} (serveur {srv})")
            else:
                print(f"compte {a} : HTTP {code} (serveur {srv})")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
