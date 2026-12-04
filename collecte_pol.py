"""Vocabulaire de la superconspiration sur /pol/ (4chan), par l'API officielle en lecture seule (2026-12-04, décision
de l'auteur : remplaçant d'Open Measures, dont l'offre gratuite refuse désormais nos demandes).

Pourquoi /pol/ : c'est l'espace marginal de référence des études sur les récits complotistes en ligne (QAnon y est né)
et l'une des plateformes que suivait Open Measures. Compartiment servi : humain:croyance_complot.

Mesure : pour chaque jour (UTC, date du message), le nombre de messages lus et le nombre de messages qui emploient le
vocabulaire FIXE de la superconspiration (Barkun) : « new world order », « deep state », « illuminati »,
« great reset », « globalists » (même liste qu'Open Measures). AUCUN TEXTE N'EST GARDÉ : le texte d'un message est lu
au passage pour le compter, puis oublié ; le registre ne contient que des comptes par jour et, pour l'état de reprise,
des numéros de fils et de messages (pas de contenu, pas d'identifiant d'auteur).

Accès : API officielle a.4cdn.org (github.com/4chan/4chan-API) ; règles respectées : une requête par seconde au plus
(PAUSE), en-tête If-Modified-Since sur les listes, 4chan cité comme source avec un lien (fiche de la carte), aucun
usage du nom ou de la marque. robots.txt vérifié (politesse.autorise).

Couverture : à chaque passage (toutes les 6 heures, serveur Oracle), les fils vivants modifiés depuis le passage
précédent (threads.json) et les fils archivés depuis (archive.json) sont lus ; seuls les messages plus récents que le
dernier compté dans ce fil sont comptés. Les fils de /pol/ disparaissent en quelques jours : pas d'historique, la série
commence au premier relevé. Le jour en cours est incomplet (l'adaptateur l'omet).

Registre : registre/pol-comptes.csv (jour, messages, complot) ; registre/pol-etat.json (dernier message compté par fil,
fils des 10 derniers jours ; date du dernier passage).
    python collecte_pol.py
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import httpx

import politesse

BASE = "https://a.4cdn.org/pol"
COMPTES = Path("registre") / "pol-comptes.csv"
ETAT = Path("registre") / "pol-etat.json"
PAUSE = 1.2                     # règle de l'API : au plus une requête par seconde
MAX_FILS = 900                  # garde-fou par passage (≈ 18 minutes)
GARDE_JOURS = 10                # l'état de reprise oublie les fils plus vieux
VOCABULAIRE = re.compile(r"\b(new world order|deep state|illuminati|great reset|globalists)\b", re.I)
BALISE = re.compile(r"<[^>]+>")


def texte(message: dict) -> str:
    """Sujet + corps d'un message, sans balises ; lu au passage, jamais enregistré."""
    brut = (message.get("sub") or "") + " " + (message.get("com") or "").replace("<br>", " ")
    return html.unescape(BALISE.sub(" ", brut))


def compter(messages: list[dict], deja: int) -> tuple[dict[str, list[int]], int]:
    """Comptes par jour (UTC) des messages de numéro > deja ; rend aussi le plus grand numéro vu."""
    par_jour: dict[str, list[int]] = {}
    dernier = deja
    for m in messages:
        no = int(m.get("no") or 0)
        if no <= deja or not m.get("time"):
            continue
        jour = datetime.fromtimestamp(int(m["time"]), timezone.utc).date().isoformat()
        c = par_jour.setdefault(jour, [0, 0])
        c[0] += 1
        c[1] += bool(VOCABULAIRE.search(texte(m)))
        dernier = max(dernier, no)
    return par_jour, dernier


def lire_comptes() -> dict[str, list[int]]:
    if not COMPTES.exists():
        return {}
    return {r["jour"]: [int(r["messages"]), int(r["complot"])] for r in csv.DictReader(COMPTES.open(encoding="utf-8"))}


def principal() -> int:
    etat = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {"fils": {}, "dernier_passage": None}
    fils: dict[str, dict] = etat.get("fils", {})
    precedent = etat.get("dernier_passage")
    maintenant = datetime.now(timezone.utc)
    comptes = lire_comptes()
    entetes = {"User-Agent": politesse.UA}
    if precedent:
        entetes["If-Modified-Since"] = format_datetime(datetime.fromisoformat(precedent), usegmt=True)
    with httpx.Client(timeout=30, follow_redirects=True) as c:
        if not politesse.autorise(c, BASE + "/threads.json"):
            print("::warning::/pol/ : robots.txt refuse l'API ; rien collecté.")
            return 0
        a_lire: dict[str, int] = {}           # fil → horodatage de dernière modification (0 si archivé)
        try:
            r = c.get(BASE + "/threads.json", headers=entetes)
            if r.status_code == 200:
                for page in r.json():
                    for t in page.get("threads", []):
                        a_lire[str(t["no"])] = int(t.get("last_modified") or 0)
            time.sleep(PAUSE)
            r2 = c.get(BASE + "/archive.json", headers=entetes)
            if r2.status_code == 200:
                for no in r2.json():
                    a_lire.setdefault(str(no), 0)
            time.sleep(PAUSE)
        except Exception as e:
            print(f"::warning::/pol/ : listes illisibles ({type(e).__name__}: {str(e)[:120]}) ; rien collecté.")
            return 1
        seuil = datetime.fromisoformat(precedent).timestamp() if precedent else 0
        cibles = [no for no, lm in a_lire.items()
                  if (lm == 0 and not fils.get(no, {}).get("clos")) or lm > seuil or no not in fils]
        cibles.sort(key=lambda no: -int(no))
        lus = nouveaux = erreurs = 0
        for no in cibles[:MAX_FILS]:
            try:
                rt = c.get(f"{BASE}/thread/{no}.json", headers={"User-Agent": politesse.UA})
                time.sleep(PAUSE)
                if rt.status_code == 404:                       # fil purgé avant lecture
                    fils.setdefault(no, {})["clos"] = True
                    continue
                rt.raise_for_status()
                messages = rt.json().get("posts", [])
            except Exception:
                erreurs += 1
                continue
            lus += 1
            info = fils.setdefault(no, {"dernier": 0})
            par_jour, dernier = compter(messages, int(info.get("dernier", 0)))
            for jour, (n, k) in par_jour.items():
                cj = comptes.setdefault(jour, [0, 0])
                cj[0] += n
                cj[1] += k
                nouveaux += n
            info["dernier"] = dernier
            info["vu"] = maintenant.date().isoformat()
            if messages and (messages[0].get("archived") or messages[0].get("closed")):
                info["clos"] = True
    limite = (maintenant - timedelta(days=GARDE_JOURS)).date().isoformat()
    fils = {no: v for no, v in fils.items() if v.get("vu", "9999") >= limite}
    COMPTES.parent.mkdir(parents=True, exist_ok=True)
    with COMPTES.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["jour", "messages", "complot"])
        for jour in sorted(comptes):
            w.writerow([jour, *comptes[jour]])
    ETAT.write_text(json.dumps({"dernier_passage": maintenant.isoformat(timespec="seconds"), "fils": fils},
                               ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"/pol/ : {len(a_lire)} fils listés, {len(cibles)} à lire, {lus} lus ({erreurs} erreurs), "
          f"{nouveaux} messages nouveaux comptés. Source : 4chan, https://boards.4chan.org/pol/")
    hier = (maintenant - timedelta(days=1)).date().isoformat()
    if hier in comptes:
        n, k = comptes[hier]
        print(f"  {hier} : {n} messages, {k} avec le vocabulaire ({1000 * k / max(n, 1):.2f} ‰)")
    return 1 if erreurs and not lus else 0


if __name__ == "__main__":
    sys.exit(principal())
