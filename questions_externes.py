"""Nouvelles questions posées hors Metaculus (proposition n°1 de l'auteur, 2026-12-13, 15 h 01 : « prévoir
algorithmiquement les questions posées à partir des possibles… sans toucher à Metaculus, et pas forcément en passant
par ForecastBench. Applique celle ci déjà »).

Chaque jour : les questions créées depuis le dernier passage sur Manifold, Polymarket et Kalshi (interfaces publiques,
sondées le 2026-12-13). On garde le titre, la date de création, la plateforme, l'identifiant et la catégorie :
JAMAIS une cote, un prix, un volume ni un nombre de parieurs (règle de l'auteur : aucune cote en entrée). Ces titres
servent seulement de cible pour mesurer si nos listes de « possibles » avaient vu venir les questions.

Kalshi ne donne pas la date de création d'un événement : un événement est « nouveau » le premier jour où on le voit
(le premier passage marque tout comme déjà vu, sans rien compter).

Écrit registre/questions-externes/<jour>.jsonl (public : titres de questions publiques, aucun texte d'article).
    uv run python questions_externes.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import politesse

DOSSIER = Path("registre") / "questions-externes"
VUS_KALSHI = DOSSIER / "kalshi-vus.txt"
MANIFOLD = "https://api.manifold.markets/v0/markets"
POLYMARKET = "https://gamma-api.polymarket.com/events"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2/events"
TAGS_POLYMARKET = ("politics", "geopolitics", "world", "elections", "economy", "finance", "business", "tech",
                   "science", "climate", "health")
PAGES_PAR_TAG = 5
RECUL_JOURS = 4                    # fenêtre relue à chaque passage (les doublons sont écartés par identifiant)
MAX_PAGES = 40
# Bruit écarté : paris courts sur les cryptomonnaies, sport, divertissement, questions personnelles ou de jeu.
BRUIT = re.compile(r"\bup or down\b|\b\d{1,2}(:\d\d)?\s?[ap]m\b.*\bet\b|\bvs\.?\b|\bmatch\b|\bgoals? scored|\bnfl\b|\bnba\b|"
                   r"\bnhl\b|\bmlb\b|\bufc\b|premier league|champions league|super bowl|world cup|grand prix|\bf1\b|"
                   r"\btennis\b|\bgolf\b|relegat|touchdown|playoff|box office|album|billboard|oscar|grammy|"
                   r"\bemmy|spotify|youtube|tiktok|twitch|streamer|\bmy\b|\bi\b|\bme\b|\bconvince the machine\b|"
                   r"\bstock market close|\bhigh temperature\b|\blow temperature\b", re.I)
CATEGORIES_KALSHI_EXCLUES = {"Sports", "Entertainment", "Crypto", "Mentions", "Social"}


class ErreurHTTP(Exception):
    pass


def obtenir(c, url: str, params: dict):
    """GET ; refait une fois après un 429 (après l'attente demandée) ; toute autre erreur lève ErreurHTTP, pour que le
    bilan dise « erreur » au lieu de compter une page vide comme un succès (relecture du 13/12)."""
    for essai in range(2):
        r = c.get(url, params=params)
        politesse.pause_api(r)
        if r.status_code == 200:
            return r.json()
        if r.status_code != 429 or essai:
            raise ErreurHTTP(f"HTTP {r.status_code}")
    raise ErreurHTTP("HTTP 429")


def bruit(titre: str) -> bool:
    return bool(BRUIT.search(titre or ""))


def ligne(plateforme: str, ident: str, titre: str, cree: str, categorie: str = "", cloture: str = "") -> dict:
    x = {"plateforme": plateforme, "id": str(ident), "titre": " ".join(str(titre).split())[:300], "cree": cree[:10],
         "categorie": categorie}
    if cloture:                                     # 2026-12-13 : échéance (banc des dossiers prêts)
        x["cloture"] = cloture[:10]
    return x


def manifold(c, depuis: str) -> list[dict]:
    out, avant = [], None
    for _ in range(MAX_PAGES):
        p = {"limit": 1000, "sort": "created-time", "order": "desc"} | ({"before": avant} if avant else {})
        L = obtenir(c, MANIFOLD, p)
        if not L:
            break
        for x in L:
            cree = datetime.fromtimestamp(x["createdTime"] / 1000, timezone.utc).date().isoformat()
            if cree >= depuis and not bruit(x.get("question", "")):
                fin = (datetime.fromtimestamp(x["closeTime"] / 1000, timezone.utc).date().isoformat()
                       if isinstance(x.get("closeTime"), (int, float)) and x["closeTime"] < 4e12 else "")
                out.append(ligne("manifold", x["id"], x.get("question", ""), cree, x.get("outcomeType", ""), fin))
        avant = L[-1]["id"]
        if datetime.fromtimestamp(L[-1]["createdTime"] / 1000, timezone.utc).date().isoformat() < depuis:
            break
    return out


def polymarket(c, depuis: str) -> list[dict]:
    """Par étiquette thématique (sondé le 13/12 : 100 événements au plus par page, dont environ 75 % de paris de cinq
    minutes sur les cryptomonnaies sans étiquette ; un décalage trop grand rend 422). Doublons écartés par identifiant."""
    out, vus = [], set()
    for tag in TAGS_POLYMARKET:
        decalage = 0
        for _ in range(PAGES_PAR_TAG):
            L = obtenir(c, POLYMARKET, {"limit": 100, "offset": decalage, "order": "createdAt", "ascending": "false",
                                        "tag_slug": tag})
            if not L:
                break
            if str(L[0].get("createdAt") or "") < str(L[-1].get("createdAt") or ""):
                raise ErreurHTTP("ordre par date de création ignoré par l'API")     # sinon des pages perdues en silence
            decalage += len(L)
            for x in L:
                cree = str(x.get("createdAt") or "")[:10]
                if cree >= depuis and x["id"] not in vus and not bruit(x.get("title", "")):
                    vus.add(x["id"])
                    tags = ",".join(t.get("label", "") for t in x.get("tags") or [] if isinstance(t, dict))[:120]
                    out.append(ligne("polymarket", x["id"], x.get("title", ""), cree, tags or tag, str(x.get("endDate") or "")))
            if str(L[-1].get("createdAt") or "")[:10] < depuis or len(L) < 100:
                break
    return out


def kalshi(c) -> tuple[list[dict], bool]:
    """(événements ouverts hors catégories exclues, liste complète ?) ; incomplète si le plafond de pages est atteint."""
    out, curseur = [], None
    for _ in range(MAX_PAGES * 5):
        d = obtenir(c, KALSHI, {"limit": 200, "status": "open"} | ({"cursor": curseur} if curseur else {}))
        for x in d.get("events") or []:
            if x.get("category") not in CATEGORIES_KALSHI_EXCLUES:
                out.append(ligne("kalshi", x["event_ticker"], x.get("title", ""), "", x.get("category", "")))
        curseur = d.get("cursor")
        if not curseur:
            return out, True
    return out, False


def nouveaux_kalshi(L: list[dict], vus: set[str], auj: str, premier: bool) -> list[dict]:
    """Événements jamais vus ; au premier passage, rien n'est « nouveau » (on ne sait pas quand ils sont nés)."""
    if premier:
        return []
    return [dict(x, cree=auj) for x in L if x["id"] not in vus and not bruit(x["titre"])]


def deja(dossier: Path, depuis: str) -> set[tuple[str, str]]:
    out = set()
    for f in dossier.glob("20*.jsonl"):
        if f.stem >= depuis:
            for l in f.read_text(encoding="utf-8").splitlines():
                x = json.loads(l)
                out.add((x["plateforme"], x["id"]))
    return out


def lire(dossier: Path = DOSSIER) -> list[dict]:
    out = []
    for f in sorted(dossier.glob("20*.jsonl")):
        out += [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    return out


def principal() -> int:
    import httpx
    auj = datetime.now(timezone.utc).date()
    depuis = (auj - timedelta(days=RECUL_JOURS)).isoformat()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    vus_avant = deja(DOSSIER, (auj - timedelta(days=RECUL_JOURS + 1)).isoformat())
    out, bilan = [], {}
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        for nom, f in (("manifold", lambda: manifold(c, depuis)), ("polymarket", lambda: polymarket(c, depuis))):
            try:
                L = [x for x in f() if (x["plateforme"], x["id"]) not in vus_avant]
            except Exception as e:                       # une plateforme en panne n'arrête pas les autres
                bilan[nom] = f"erreur {type(e).__name__} {e}"[:120]
                continue
            out += L
            bilan[nom] = len(L)
        try:
            premier = not VUS_KALSHI.exists()
            vus = set(VUS_KALSHI.read_text(encoding="utf-8").split()) if not premier else set()
            K, complet = kalshi(c)
            # plafond atteint : des événements jamais vus seraient comptés « nouveaux » à tort ; rien ce jour-là
            N = nouveaux_kalshi(K, vus, auj.isoformat(), premier or not complet)
            out += N
            VUS_KALSHI.write_text("\n".join(sorted(vus | {x["id"] for x in K})) + "\n", encoding="utf-8")
            bilan["kalshi"] = (len(N) if complet else "plafond de pages atteint : rien compté") if not premier \
                else "premier passage : événements marqués comme vus"
        except Exception as e:
            bilan["kalshi"] = f"erreur {type(e).__name__} {e}"[:120]
    vus_ids = set()
    uniques = []
    for x in out:
        if (x["plateforme"], x["id"]) not in vus_ids:
            vus_ids.add((x["plateforme"], x["id"]))
            uniques.append(x)
    f = DOSSIER / f"{auj.isoformat()}.jsonl"
    anciens = f.read_text(encoding="utf-8") if f.exists() else ""
    with f.open("w", encoding="utf-8") as h:
        h.write(anciens + "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in uniques))
    print(json.dumps({"jour": auj.isoformat(), "nouvelles": len(uniques), **bilan}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
