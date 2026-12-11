"""Réserve de sources (décision de l'auteur du 2026-12-11, 21 h 08 : « on récupère tout ce qu'on peut récupérer ») :
sources tirées de la liste d'entraînement de Chronos-3 (registre/pistes-sources/chronos3-donnees.json), collectées en
séries résumées. Lot 1 : API publiques sans clé. robots.txt vérifié sur l'adresse réellement appelée ; pas de gros
fichiers ; rien n'entre dans la carte sans l'accord de l'auteur. Elia (Belgique) : robots.txt l'interdit, écarté.

Écrit registre/reserve/<source>.csv (serie, jour, valeur) ; chaque passage relit la fin récente et complète.
  cftc      : positions hebdomadaires (CFTC, domaine public) : net des non-commerciaux et intérêt ouvert, 6 contrats
  energinet : prix de l'électricité au jour le jour, Danemark ouest et est, moyenne quotidienne en euros (CC BY 4.0)
  openalex  : publications mensuelles, total et intelligence artificielle (CC0)
  ioda      : préfixes internet visibles (BGP) par pays et par jour (IODA, Georgia Tech, à partir de Route Views
              et RIPE) ; une baisse = coupure
  lichess   : parties classées par mois (CC0)

    python collecte_reserve.py [source ...]      # par défaut : toutes
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

import politesse

DOSSIER = Path("registre") / "reserve"
DEBUT = "2010-01-01"
CFTC = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
CONTRATS = {"067651": "petrole_wti", "088691": "or", "13874A": "sp500", "209742": "nasdaq100", "043602": "taux_10ans",
            "133741": "bitcoin"}
ENERGINET = "https://api.energidataservice.dk/dataset/{d}"
OPENALEX = "https://api.openalex.org/works"
CONCEPT_IA = "C154945302"
IODA = "https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/{p}"
PAYS_IODA = ["UA", "RU", "IR", "IQ", "SY", "LB", "SD", "ET", "MM", "VE", "CN", "IN", "PK", "AF", "YE", "LY", "CU",
             "BY", "KP", "TR", "EG", "IL", "PS", "SO", "ML", "BF", "NE", "HT", "NG", "KE"]
LICHESS = "https://database.lichess.org/standard/counts.txt"


# ------------------------------------------------------------------ fichiers
def lire(source: str) -> dict[tuple[str, str], float]:
    f = DOSSIER / f"{source}.csv"
    if not f.exists():
        return {}
    return {(r["serie"], r["jour"]): float(r["valeur"]) for r in csv.DictReader(f.open(encoding="utf-8"))}


def ecrire(source: str, d: dict[tuple[str, str], float]) -> None:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with (DOSSIER / f"{source}.csv").open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(["serie", "jour", "valeur"])
        for (s, j), v in sorted(d.items()):
            w.writerow([s, j, round(v, 6)])


def obtenir(c: httpx.Client, url: str, params: dict | None = None):
    if not politesse.autorise(c, url):
        raise PermissionError(f"robots.txt : {url}")
    for essai in range(6):
        r = c.get(url, params=params)
        if r.status_code in (429, 502, 503, 504):
            # 2026-12-11 : Energinet a répondu 429 au premier lot → on respecte Retry-After, sinon attente croissante
            try:
                attente = float(r.headers.get("Retry-After") or 0)
            except ValueError:
                attente = 0.0
            time.sleep(min(max(attente, 15 * (essai + 1)), 300))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()


# ------------------------------------------------------------------ sources
def lignes_cftc(rows: list[dict]) -> dict[tuple[str, str], float]:
    out = {}
    for r in rows:
        nom = CONTRATS.get(str(r.get("cftc_contract_market_code", "")).strip())
        j = str(r.get("report_date_as_yyyy_mm_dd", ""))[:10]
        try:
            lg, ct, oi = (float(r["noncomm_positions_long_all"]), float(r["noncomm_positions_short_all"]),
                          float(r["open_interest_all"]))
        except (KeyError, TypeError, ValueError):
            continue
        if nom and j:
            out[(f"{nom}:net_non_commerciaux", j)] = lg - ct
            out[(f"{nom}:interet_ouvert", j)] = oi
            out[(f"{nom}:part_nette", j)] = (lg - ct) / oi if oi else 0.0
    return out


def cftc(c: httpx.Client, d: dict) -> dict:
    debut = max([j for (_, j) in d] + [DEBUT])[:10] if d else DEBUT
    debut = (date.fromisoformat(debut) - timedelta(days=28)).isoformat()
    codes = ",".join(f"'{k}'" for k in CONTRATS)
    r = obtenir(c, CFTC, {"$where": f"cftc_contract_market_code in ({codes}) AND report_date_as_yyyy_mm_dd >= '{debut}'",
                          "$limit": 50000, "$order": "report_date_as_yyyy_mm_dd"})
    d.update(lignes_cftc(r.json()))
    return d


def jours_energinet(records: list[dict]) -> dict[tuple[str, str], float]:
    acc: dict[tuple[str, str], list[float]] = {}
    for x in records:
        heure = x.get("HourDK") or x.get("TimeDK") or ""
        prix = x.get("SpotPriceEUR", x.get("DayAheadPriceEUR"))
        zone = x.get("PriceArea")
        if heure and prix is not None and zone in ("DK1", "DK2"):
            acc.setdefault((f"prix_jour_{zone.lower()}", heure[:10]), []).append(float(prix))
    return {k: sum(v) / len(v) for k, v in acc.items()}


def energinet(c: httpx.Client, d: dict) -> dict:
    fin = (date.today() + timedelta(days=2)).isoformat()
    for jeu, debut_jeu in (("Elspotprices", "2015-01-01"), ("DayAheadPrices", "2025-09-01")):
        deja = [j for (s, j) in d if s.startswith("prix_jour")]
        debut = max(debut_jeu, (date.fromisoformat(max(deja)) - timedelta(days=7)).isoformat()) if deja else debut_jeu
        if jeu == "Elspotprices" and debut >= "2025-10-01":
            continue
        a = date.fromisoformat(debut)
        while a.isoformat() < fin:
            b = min(date(a.year + 1, 1, 1), date.fromisoformat(fin))
            r = obtenir(c, ENERGINET.format(d=jeu), {"start": a.isoformat(), "end": b.isoformat(), "limit": 0,
                                                     "filter": json.dumps({"PriceArea": ["DK1", "DK2"]})})
            d.update(jours_energinet(r.json().get("records") or []))
            a = b
            time.sleep(10)
    return d


def openalex(c: httpx.Client, d: dict) -> dict:
    mois_faits = {j for (s, j) in d if s == "publications_total"}
    a = date(2015, 1, 1)
    limite = date.today().replace(day=1)
    while a < limite:
        b = (a + timedelta(days=32)).replace(day=1)
        j = a.isoformat()[:7]
        if j not in mois_faits or a >= (limite - timedelta(days=100)):
            for serie, filtre in (("publications_total", ""), ("publications_ia", f",concepts.id:{CONCEPT_IA}")):
                r = obtenir(c, OPENALEX, {"filter": f"from_publication_date:{a.isoformat()},to_publication_date:"
                                                    f"{(b - timedelta(days=1)).isoformat()}{filtre}", "per_page": 1})
                d[(serie, j)] = float(r.json()["meta"]["count"])
                time.sleep(0.5)
        a = b
    return d


def ioda(c: httpx.Client, d: dict) -> dict:
    an_courant = date.today().year
    for p in PAYS_IODA:
        mois_faits = {j[:7] for (s, j) in d if s == f"bgp:{p}"}
        maintenant = datetime.now(timezone.utc)
        # 2026-12-11 : une année entière avec maxPoints → 400 au premier lot ; la sonde (un jour, sans maxPoints)
        # répond 200 → requêtes mensuelles sans maxPoints (≈ 8 640 points de 5 min), le mois courant et le
        # précédent toujours relus
        for an, m in [(a, mm) for a in range(2022, an_courant + 1) for mm in range(1, 13)]:
            debut = datetime(an, m, 1, tzinfo=timezone.utc)
            if debut >= maintenant:
                break
            suivant = datetime(an + (m == 12), m % 12 + 1, 1, tzinfo=timezone.utc)
            if f"{an}-{m:02d}" in mois_faits and suivant < maintenant - timedelta(days=31):
                continue
            t0, t1 = int(debut.timestamp()), int(min(suivant, maintenant).timestamp())
            r = obtenir(c, IODA.format(p=p), {"from": t0, "until": t1, "datasource": "bgp"})
            for bloc in (r.json().get("data") or [[]])[0]:
                pas, depart = int(bloc.get("step") or 0), int(bloc.get("from") or 0)
                par_jour: dict[str, list[float]] = {}
                for k, v in enumerate(bloc.get("values") or []):
                    if v is None or not pas:
                        continue
                    j = datetime.fromtimestamp(depart + k * pas, tz=timezone.utc).date().isoformat()
                    par_jour.setdefault(j, []).append(float(v))
                for j, vs in par_jour.items():
                    if debut.date().isoformat() <= j < suivant.date().isoformat():  # jours entiers du mois seulement
                        d[(f"bgp:{p}", j)] = sum(vs) / len(vs)
            time.sleep(1)
    return d


def parties_lichess(texte: str) -> dict[tuple[str, str], float]:
    """2026-12-11 : la page d'accueil remplit son tableau en JavaScript (0 valeur au premier lot) → fichier texte
    standard/counts.txt, une ligne par mois : « lichess_db_standard_rated_2024-11.pgn.zst 93123456 »."""
    out = {}
    for ligne in texte.splitlines():
        m = re.search(r"(\d{4})-(\d{2})\.pgn", ligne)
        n = re.findall(r"\b\d[\d,]*\b", ligne[m.end():] if m else "")
        if m and n:
            out[("parties_classees", f"{m.group(1)}-{m.group(2)}")] = float(n[-1].replace(",", ""))
    return out


def lichess(c: httpx.Client, d: dict) -> dict:
    d.update(parties_lichess(obtenir(c, LICHESS).text))
    return d


SOURCES = {"cftc": cftc, "energinet": energinet, "openalex": openalex, "ioda": ioda, "lichess": lichess}


def principal(quoi: list[str]) -> int:
    echecs = 0
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=180) as c:
        for s in quoi or list(SOURCES):
            d = lire(s)
            avant = len(d)
            try:
                d = SOURCES[s](c, d)
                ecrire(s, d)
                print(f"{s} : {len(d)} valeurs ({len(d) - avant:+d}), {len({k[0] for k in d})} séries")
            except Exception as e:
                echecs += 1
                ecrire(s, d) if d else None
                print(f"{s} : échec {type(e).__name__} {str(e)[:200]}")
    return 1 if echecs == len(quoi or SOURCES) else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
