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
import statistics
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
# lot 2 (accord de l'auteur, 2026-12-11, 23 h 17 ; sonde du 2026-12-11 : réponses JSON confirmées)
ELEXON = "https://data.elexon.co.uk/bmrs/api/v1/demand/outturn/daily"
BTS_TSI = "https://data.bts.gov/resource/bw6n-ddqk.json"
SSB_IPC = "https://data.ssb.no/api/v0/en/table/14710"
SNOTEL = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1"
SNOTEL_ETATS = ("AK", "AZ", "CA", "CO", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY")
CSO_IPC = "https://ws.cso.ie/public/api.restful/PxStat.Data.Cube_API.ReadDataset/CPM01/JSON-stat/2.0/en"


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


def elexon(c: httpx.Client, d: dict) -> dict:
    """Demande électrique quotidienne de Grande-Bretagne (INDOD, MWh), par tranches de 90 jours depuis 2016."""
    deja = [j for (s, j) in d if s == "demande_gb"]
    a = date.fromisoformat(max(deja)) - timedelta(days=14) if deja else date(2016, 1, 1)
    fin = date.today()
    while a <= fin:
        b = min(a + timedelta(days=89), fin)
        r = obtenir(c, ELEXON, {"settlementDateFrom": a.isoformat(), "settlementDateTo": b.isoformat(), "format": "json"})
        for x in r.json().get("data") or []:
            if x.get("settlementDate") and x.get("demand") is not None:
                d[("demande_gb", str(x["settlementDate"])[:10])] = float(x["demand"])
        a = b + timedelta(days=1)
        time.sleep(1)
    return d


def lignes_bts(rows: list[dict]) -> dict[tuple[str, str], float]:
    """Indice des services de transport (mensuel) : toutes les colonnes numériques dont le nom commence par « tsi »."""
    out = {}
    for r in rows:
        j = next((str(v)[:10] for k, v in r.items() if "date" in k.lower() and v), "")
        if not j:
            continue
        for k, v in r.items():
            if k.lower().startswith("tsi"):
                try:
                    out[(k.lower(), j[:7])] = float(v)
                except (TypeError, ValueError):
                    pass
    return out


def bts(c: httpx.Client, d: dict) -> dict:
    d.update(lignes_bts(obtenir(c, BTS_TSI, {"$limit": 50000}).json()))
    return d


def _choisir_total(codes: list[str], etiquettes: dict) -> int:
    """Index de la catégorie d'ensemble : « All items », sinon « total », sinon la première."""
    for mot in ("all items", "total"):
        for i, code in enumerate(codes):
            if mot in str(etiquettes.get(code, "")).lower():
                return i
    return 0


def lignes_jsonstat(js: dict, gardes: dict[str, str] | None = None, prefixe: str = "") -> dict[tuple[str, str], float]:
    """JSON-stat 2.0 (PxStat de la CSO, PxWeb de la SSB) → {(série, mois)}. Dimension statistique : STATISTIC ou
    ContentsCode ; temps : TLIST(…) ou Tid, mois « 197511 », « 1975M11 ». ``gardes`` : code → nom de série ; sans
    ``gardes``, toutes les statistiques, nommées ``prefixe`` + code. Les autres dimensions prennent la catégorie
    d'ensemble (« All items », sinon « total », sinon la première).
    2026-12-12 : la CSO écrit les mois « 197511 » (0 valeur au premier passage, qui attendait « 1975M11 »)."""
    ids, tailles, dims = js["id"], js["size"], js["dimension"]
    valeurs = js["value"]
    index = {k: (dims[k]["category"].get("index") or []) for k in ids}
    index = {k: (sorted(v, key=v.get) if isinstance(v, dict) else list(v)) for k, v in index.items()}
    stat = next(k for k in ids if k in ("STATISTIC", "ContentsCode"))
    temps = next(k for k in ids if k.startswith("TLIST") or k == "Tid")
    fixe = {k: _choisir_total(index[k], dims[k]["category"].get("label") or {}) for k in ids if k not in (stat, temps)}
    if gardes is None:
        gardes = {code: prefixe + code for code in index[stat]}
    out = {}
    for code, nom in gardes.items():
        if code not in index[stat]:
            continue
        for it, periode in enumerate(index[temps]):
            pos = {**fixe, stat: index[stat].index(code), temps: it}
            flat = 0
            for k, n in zip(ids, tailles):
                flat = flat * n + pos[k]
            v = valeurs[flat] if isinstance(valeurs, list) else valeurs.get(str(flat))
            m = re.match(r"^(\d{4})M?(\d{2})$", str(periode))
            if v is not None and m:
                out[(nom, f"{m.group(1)}-{m.group(2)}")] = float(v)
    return out


def cso(c: httpx.Client, d: dict) -> dict:
    """Prix à la consommation en Irlande (CPM01, mensuel depuis 1975) : les 8 statistiques, ensemble des produits."""
    d.update(lignes_jsonstat(obtenir(c, CSO_IPC).json(), prefixe="ipc_irlande_"))
    return d


def requete_pxweb(meta: dict) -> dict:
    """Requête PxWeb (SSB) : toutes les statistiques et tous les mois, la catégorie d'ensemble pour le reste."""
    q = []
    for v in meta["variables"]:
        code = v["code"]
        if code in ("ContentsCode", "Tid") or v.get("time"):
            q.append({"code": code, "selection": {"filter": "all", "values": ["*"]}})
        else:
            i = _choisir_total(v["values"], dict(zip(v["values"], v.get("valueTexts", []))))
            q.append({"code": code, "selection": {"filter": "item", "values": [v["values"][i]]}})
    return {"query": q, "response": {"format": "json-stat2"}}


def ssb(c: httpx.Client, d: dict) -> dict:
    """Prix à la consommation en Norvège (table 14710, mensuel depuis 1920)."""
    meta = obtenir(c, SSB_IPC).json()
    time.sleep(1)
    r = c.post(SSB_IPC, json=requete_pxweb(meta))
    r.raise_for_status()
    d.update(lignes_jsonstat(r.json(), prefixe="ipc_norvege_"))
    return d


def snotel(c: httpx.Client, d: dict) -> dict:
    """Équivalent en eau de la neige (WTEQ, pouces), médiane quotidienne des stations SNOTEL par État de l'Ouest
    américain, depuis 2000 (les 2 dernières années relues à chaque passage)."""
    deja = [j for (s, j) in d if s.startswith("neige_")]
    debut = (date.fromisoformat(max(deja)) - timedelta(days=730)).isoformat() if deja else "2000-01-01"
    for etat in SNOTEL_ETATS:
        st = obtenir(c, SNOTEL + "/stations", {"stationTriplets": f"*:{etat}:SNTL",
                                               "returnForecastPointMetadata": "false"}).json()
        triplets = [s["stationTriplet"] for s in st]
        par_jour: dict[str, list[float]] = {}
        for k in range(0, len(triplets), 40):
            time.sleep(1)
            r = obtenir(c, SNOTEL + "/data", {"stationTriplets": ",".join(triplets[k:k + 40]), "elements": "WTEQ",
                                              "duration": "DAILY", "beginDate": debut,
                                              "endDate": date.today().isoformat()})
            for s in r.json():
                for el in s.get("data") or []:
                    for x in el.get("values") or []:
                        if x.get("value") is not None and x.get("date"):
                            par_jour.setdefault(x["date"][:10], []).append(float(x["value"]))
        for j, vs in par_jour.items():
            if len(vs) >= 5:
                d[(f"neige_{etat.lower()}", j)] = float(statistics.median(vs))
    return d


SG_API = "https://api-production.data.gov.sg/v2/public/api"
SG_COLLECTIONS = (390, 382, 389, 392)          # statistiques maritimes de la MPA (Singapour)


def conteneurs_sg(c: httpx.Client, d: dict) -> dict:
    """2026-12-13 (puits des hypothèses grises, accord de l'auteur 9 h 36 « branche tout ce que tu peux ») : trafic de
    conteneurs mensuel du port de Singapour (MPA, data.gov.sg, licence Singapore Open Data). Le jeu « Container
    Throughput, Monthly » est retrouvé par son nom dans les collections maritimes, puis téléchargé (CSV officiel)."""
    ident = None
    for col in SG_COLLECTIONS:
        try:
            m = obtenir(c, f"{SG_API}/collections/{col}/metadata").json().get("data") or {}
        except Exception:
            continue
        for ds in ((m.get("collectionMetadata") or {}).get("childDatasets") or []):
            try:
                n = (obtenir(c, f"{SG_API}/datasets/{ds}/metadata").json().get("data") or {}).get("name", "")
            except Exception:
                continue
            if "container throughput" in n.lower() and "monthly" in n.lower():
                ident = ds
                break
        if ident:
            break
    if not ident:
        raise LookupError("jeu « Container Throughput, Monthly » introuvable sur data.gov.sg")
    url = None
    for _ in range(10):
        r = obtenir(c, f"https://api-open.data.gov.sg/v1/public/api/datasets/{ident}/poll-download").json()
        url = (r.get("data") or {}).get("url")
        if url:
            break
        obtenir(c, f"https://api-open.data.gov.sg/v1/public/api/datasets/{ident}/initiate-download")
        time.sleep(5)
    if not url:
        raise LookupError("téléchargement data.gov.sg indisponible")
    texte = c.get(url).text
    lignes = list(csv.reader(texte.splitlines()))
    return {**d, **lignes_conteneurs_sg(lignes)}


def lignes_conteneurs_sg(lignes: list[list[str]]) -> dict:
    """CSV de data.gov.sg, en long (« month, container_throughput ») ou en large (« DataSeries, 2025Dec, … »).
    Valeur : milliers d'EVP (TEU) du mois, série « teu_SG », datée au 1er du mois."""
    out = {}
    if not lignes:
        return out
    tete = [x.strip().lower() for x in lignes[0]]
    if "month" in tete:
        im = tete.index("month")
        iv = next((i for i, x in enumerate(tete) if i != im and ("throughput" in x or "teu" in x or "value" in x)), None)
        for l in lignes[1:]:
            if iv is None or len(l) <= max(im, iv):
                continue
            m = re.match(r"^(\d{4})-(\d{2})", l[im].strip())
            try:
                v = float(l[iv].replace(",", ""))
            except ValueError:
                continue
            if m:
                out[("teu_SG", f"{m.group(1)}-{m.group(2)}-01")] = v
        return out
    mois = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
    rangs = [l for l in lignes[1:] if l and "container" in l[0].lower()]
    rang = next((l for l in rangs if "total" in l[0].lower()), rangs[0] if rangs else None)
    if rang:
        for col, val in zip(lignes[0][1:], rang[1:]):
            m = re.match(r"^(\d{4})\s*([A-Za-z]{3})", col.strip())
            try:
                v = float(val.replace(",", ""))
            except ValueError:
                continue
            if m and m.group(2).lower() in mois:
                out[("teu_SG", f"{m.group(1)}-{mois[m.group(2).lower()]:02d}-01")] = v
    return out


CREA = "https://api.russiafossiltracker.com/v0/counter"


def crea(c: httpx.Client, d: dict) -> dict:
    """2026-12-13 (accord de l'auteur, 11 h 50) : paiements quotidiens pour les combustibles fossiles russes, en euros,
    depuis le 24 février 2022 (Russia Fossil Tracker, CREA ; API publique, outils « libres d'usage et de partage »).
    Séries « eur_<groupe> » (pétrole brut, produits, gaz par gazoduc, GNL, charbon…) et « eur_total »."""
    r = obtenir(c, f"{CREA}?format=csv&aggregate_by=date,commodity_group&date_from=2022-02-24")
    return {**d, **lignes_crea(list(csv.DictReader(r.text.splitlines())))}


def lignes_crea(lignes: list[dict]) -> dict:
    out: dict = {}
    for l in lignes:
        if (l.get("pricing_scenario") or "default") != "default":
            continue
        j, g = (l.get("date") or "")[:10], re.sub(r"[^a-z0-9]+", "_", (l.get("commodity_group") or "").lower()).strip("_")
        try:
            v = float(l.get("value_eur") or "")
        except ValueError:
            continue
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", j) or not g:
            continue
        out[(f"eur_{g}", j)] = out.get((f"eur_{g}", j), 0.0) + v
        out[("eur_total", j)] = out.get(("eur_total", j), 0.0) + v
    return out


SOURCES = {"cftc": cftc, "energinet": energinet, "openalex": openalex, "ioda": ioda, "lichess": lichess, "elexon": elexon, "bts": bts, "cso": cso,
           "ssb": ssb, "snotel": snotel, "conteneurs_sg": conteneurs_sg, "crea": crea}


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
