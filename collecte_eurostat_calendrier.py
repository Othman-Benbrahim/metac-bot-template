"""Calendrier de publication d'Eurostat (registre des moments de décision, 2026-12-06, accord de l'auteur 19 h 44).

Source officielle prévue pour la lecture automatique : le calendrier internet au format ICS (adresse ICS ci-dessous ;
jusqu'au 9 déc. 2026 https://ec.europa.eu/eurostat/cache/RELEASE_CALENDAR/calendar_EN.ics, devenue introuvable) (mis à jour par Eurostat à 11 h et 23 h ; page
« Internet calendar » d'Eurostat). robots.txt est lu AVANT chaque téléchargement ; si l'adresse y est interdite, rien
n'est téléchargé et le fichier précédent est gardé.

On ne garde que les indicateurs clés de la zone euro (inflation, PIB, chômage, production industrielle, commerce de
détail) : date, publication, résumé de l'événement. Écrit registre/calendrier-eurostat.csv (date|indicateur|titre).
    uv run python collecte_eurostat_calendrier.py
"""
from __future__ import annotations

import re
import sys
import urllib.robotparser
from datetime import date
from pathlib import Path

import httpx

# 2026-12-09 : l'ancienne adresse (cache/RELEASE_CALENDAR/calendar_EN.ics) répond 404 depuis le serveur ; flux iCalendar
# actuel du calendrier de publication (bouton « Want to subscribe? »), thème 0 = tous, catégorie 2 = indicateurs euro.
ICS = "https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=2"
ROBOTS = "https://ec.europa.eu/robots.txt"
AGENT = "alphabet-bot (calendrier)"
SORTIE = Path("registre") / "calendrier-eurostat.csv"
INDICATEURS = [("inflation", re.compile(r"\b(HICP|inflation)\b", re.I)),
               ("pib", re.compile(r"\bGDP\b", re.I)),
               ("chomage", re.compile(r"\bunemployment\b", re.I)),
               ("production", re.compile(r"\bindustrial production\b", re.I)),
               ("commerce", re.compile(r"\bretail trade\b", re.I))]


def deplier(texte: str) -> list[str]:
    """Lignes ICS dépliées (une ligne qui commence par un espace continue la précédente, RFC 5545)."""
    out: list[str] = []
    for l in texte.replace("\r\n", "\n").split("\n"):
        if l[:1] in (" ", "\t") and out:
            out[-1] += l[1:]
        else:
            out.append(l)
    return out


def evenements(texte: str) -> list[dict]:
    E, cur = [], None
    for l in deplier(texte):
        if l == "BEGIN:VEVENT":
            cur = {}
        elif l == "END:VEVENT" and cur is not None:
            E.append(cur)
            cur = None
        elif cur is not None and ":" in l:
            k, v = l.split(":", 1)
            k = k.split(";", 1)[0]
            if k == "DTSTART":
                m = re.match(r"(\d{4})(\d{2})(\d{2})", v)
                if m:
                    cur["date"] = f"{m[1]}-{m[2]}-{m[3]}"
            elif k == "SUMMARY":
                cur["titre"] = v.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
    return E


def cles(E: list[dict], depuis: str) -> list[dict]:
    out = []
    for e in E:
        if not e.get("date") or e["date"] < depuis or not e.get("titre"):
            continue
        for nom, motif in INDICATEURS:
            if motif.search(e["titre"]):
                out.append({"date": e["date"], "indicateur": nom, "titre": e["titre"][:200].replace("|", "/")})
                break
    return sorted({(x["date"], x["indicateur"], x["titre"]): x for x in out}.values(), key=lambda x: (x["date"], x["indicateur"]))


def autorise(client, url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser()
    r = client.get(ROBOTS)
    if r.status_code >= 400:
        return r.status_code < 500          # pas de robots.txt (4xx) : permis ; serveur en panne (5xx) : on s'abstient
    rp.parse(r.text.splitlines())
    return rp.can_fetch(AGENT, url)


def principal(client=None) -> int:
    propre = client is None
    client = client or httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": AGENT})
    try:
        if not autorise(client, ICS):
            print("robots.txt interdit le calendrier : rien téléchargé, fichier précédent gardé")
            return 0
        r = client.get(ICS)
        r.raise_for_status()
        L = cles(evenements(r.text), date.today().replace(day=1).isoformat())
    finally:
        if propre:
            client.close()
    if not L:
        print("aucun indicateur clé trouvé : fichier précédent gardé")
        return 0
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text("date|indicateur|titre\n" + "".join(f"{x['date']}|{x['indicateur']}|{x['titre']}\n" for x in L),
                      encoding="utf-8")
    print(f"Eurostat : {len(L)} publications clés → {SORTIE}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
