"""Puits de données (0.7.0) : des bases ouvertes interrogées directement, pour trois usages.

  1. Bras B : une SÉRIE datée que le code compte lui-même (combien de fenêtres de la durée de la question ont vu le
     seuil franchi). Le modèle choisit la série et le seuil dans un catalogue fermé ; il ne fournit aucun nombre.
  2. État présent : des faits datés et sourcés, donnés au lecteur à côté des résultats de recherche.
  3. Tests rétrospectifs : chaque connecteur est borné à la date d'information (`avant`). Wikipedia rend l'article
     tel qu'il était, la Wayback Machine la page telle qu'elle était, FRED la série telle qu'elle était publiée
     (millésimes ALFRED) ; les autres écartent tout point postérieur.

Chaque connecteur rend un relevé : {"source", "titre", "url", "debut", "points": [{"date", "valeur", "titre", "url",
"extrait"}]}. Un connecteur sans sa clé lève `SansCle` : il est sauté, jamais bloquant.

Clés (secrets GitHub) : FRED_API_KEY, FIRMS_MAP_KEY, UCDP_TOKEN (reçue le 2026-11-13 ; 5 000 requêtes par jour), BLS_API_KEY
(facultative), CENSUS_API_KEY (facultative, 0.10.93).
Toutes les autres sources sont sans clé.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from typing import Awaitable, Callable

import httpx

DELAI = 40
MAX_POINTS = 5000
# Politique de Wikimedia : « nom/version (contact) bibliothèque/version », contact = une URL.
AGENT = (f"AlphabetForecastBot/0.7 (https://github.com/Othman-Benbrahim/metac-bot-template; open-source forecasting "
         f"research) httpx/{httpx.__version__}")


class SansCle(RuntimeError):
    """La clé du connecteur manque : il est sauté."""


def _cle(var: str) -> str:
    v = os.environ.get(var)
    if not v:
        raise SansCle(f"{var} absente")
    return v


SECRETS_URL = re.compile(r"((?:api_?key|apikey|key|token|access_?token|appid|app_key|secret)=)[^&\s'\"]+", re.I)


def masquer(texte: str) -> str:
    """0.10.17 : retire les clés d'API des URL avant tout message d'erreur (le registre est public)."""
    return SECRETS_URL.sub(r"\1***", str(texte))


class ErreurSource(RuntimeError):
    """Erreur HTTP d'une source, message sans clé."""


def _corps(r) -> str:
    """0.10.94 : le début de la réponse, sans clé et sur une ligne (sonde du 2026-11-14 : trois sources en erreur sans
    que l'on sache pourquoi)."""
    try:
        t = re.sub(r"<[^>]+>", " ", r.text or "")
    except Exception:
        return ""
    t = " ".join(t.split())[:240]
    return f" — réponse : {masquer(t)}" if t else ""


def _verifier(r) -> None:
    try:
        r.raise_for_status()
    except httpx.HTTPStatusError as e:
        raise ErreurSource(masquer(e) + _corps(r)) from None


async def _get(url: str, params: dict | None = None, headers: dict | None = None, json_: bool = True):
    async with httpx.AsyncClient(timeout=DELAI, follow_redirects=True,
                                 headers={"User-Agent": AGENT, **(headers or {})}) as c:
        r = await c.get(url, params=params)
        _verifier(r)
        if not json_:
            return r.text
        try:
            return r.json()
        except ValueError:
            raise ErreurSource(f"réponse non JSON (HTTP {r.status_code}){_corps(r)}") from None


async def _get_octets(url: str) -> bytes:
    """0.10.10 : un fichier binaire (archive ZIP)."""
    async with httpx.AsyncClient(timeout=DELAI, follow_redirects=True, headers={"User-Agent": AGENT}) as c:
        r = await c.get(url)
        _verifier(r)
        return r.content


def _jour(v) -> str | None:
    """Une date lisible en AAAA-MM-JJ (années et mois complétés au premier jour), ou None."""
    s = str(v or "").strip()
    m = re.match(r"(\d{4})(?:-?(\d{2}))?(?:-?(\d{2}))?", s)
    if not m:
        return None
    a, mo, j = m.group(1), m.group(2) or "01", m.group(3) or "01"
    if not ("01" <= mo <= "12" and "01" <= j <= "31"):
        return None
    return f"{a}-{mo}-{j}"


def _num(v) -> float | None:
    try:
        x = float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _publie_le(p: dict, retard: int) -> str:
    """0.8.0 (audit M-05) : la date à laquelle un point était CONNU. La date d'un point est celle de sa période (un mois,
    une année) ; la valeur n'est publiée qu'après. Un point peut porter sa propre date de publication (`publie_le`)."""
    if p.get("publie_le"):
        return p["publie_le"]
    return (date.fromisoformat(p["date"]) + timedelta(days=retard)).isoformat() if retard else p["date"]


def _borne(points: list[dict], avant: date | None, retard: int = 0) -> list[dict]:
    garde = [p for p in points if p.get("date") and (avant is None or _publie_le(p, retard) <= avant.isoformat())]
    return sorted(garde, key=lambda p: p["date"])[-MAX_POINTS:]


def _releve(source: str, titre: str, url: str, points: list[dict], avant: date | None, debut: str | None = None,
            retard: int = 0, **extra) -> dict:
    pts = _borne(points, avant, retard)
    if retard:
        extra.setdefault("retard_publication_jours", retard)
    return {"source": source, "titre": titre, "url": url, "debut": debut or (pts[0]["date"] if pts else None),
            "date_limite": avant.isoformat() if avant else None, "points": pts, **extra}


# 0.10.189 (audit « fuite temporelle ALFRED / FRED », 2026-11-16) : séries FRED dont les valeurs passées ne sont pas
# révisées (cotations quotidiennes de marché, taux fixés le jour même) ; elles seules peuvent être lues sans millésime.
# Liste fermée, fixée avant tout regard sur les scores ; toute autre série exige un millésime ALFRED valide.
MARCHES_NON_REVISES = re.compile(
    r"^(SP500|DJIA|NASDAQ100|NASDAQCOM|VIXCLS|GVZCLS|OVXCLS|VXNCLS|DGS\d+MO|DGS\d+|DFII\d+|DTB\d+|T\d+Y\d*M?|"
    r"T\d+YIE|T5YIFR|DFF|EFFR|IORB|SOFR|SOFR\d+DAYAVG|SOFRINDEX|OBFR|DEX[A-Z]{4}|DTWEX[A-Z]+|DCOILWTICO|DCOILBRENTEU|"
    r"DHHNGSP|DAAA|DBAA|AAA10Y|BAA10Y|BAML[A-Z0-9]+|CBBTCUSD|CBETHUSD|CBLTCUSD|CBBCHUSD)$")


def marche_non_revise(serie: str) -> bool:
    return bool(MARCHES_NON_REVISES.match(str(serie or "").upper()))


# --------------------------------------------------------------------------- séries (comptables)

async def fred(serie: str, avant: date | None = None, debut: str | None = None) -> dict:
    """FRED ; avec `avant`, les millésimes ALFRED : la série telle qu'elle était publiée ce jour-là."""
    p = {"series_id": serie, "api_key": _cle("FRED_API_KEY"), "file_type": "json"}
    if debut:
        p["observation_start"] = debut
    if avant:
        # 0.10.17 : FRED compte les jours à l'heure de Saint-Louis ; un millésime daté d'« aujourd'hui » en UTC peut être
        # dans son futur (erreur 400). On lit donc au plus le millésime de la veille : jamais d'information postérieure.
        rt = min(avant, datetime.now(timezone.utc).date() - timedelta(days=1))
        p.update(realtime_start=rt.isoformat(), realtime_end=rt.isoformat(), observation_end=avant.isoformat())
    extra = {}
    try:
        d = await _get("https://api.stlouisfed.org/fred/series/observations", p)
    except ErreurSource as e:
        # 0.10.74 : certaines séries (marchés quotidiens sous licence, ex. SP500, banc du 2026-11-13) n'ont pas de
        # millésimes ALFRED : FRED refuse la requête (400). On relit la série publiée aujourd'hui, toujours coupée à la
        # date d'information (observation_end) ; le relevé le dit, car une révision postérieure a pu s'y glisser
        # (sans effet pour une série de marché, qui n'est pas révisée).
        if not avant or "400" not in str(e):
            raise
        if not marche_non_revise(serie):
            # 0.10.189 (audit ALFRED) : une série révisable sans millésime n'est pas relue au présent pour une date
            # passée (fuite temporelle) ; seules les cotations de marché de la liste fermée le sont.
            raise ErreurSource(f"{serie} : pas de millésime ALFRED, série révisable, lecture au présent refusée") from e
        p = {k: v for k, v in p.items() if k not in ("realtime_start", "realtime_end")}
        d = await _get("https://api.stlouisfed.org/fred/series/observations", p)
        extra["millesime"] = "indisponible : série publiée aujourd'hui, coupée à la date d'information"
    pts = [{"date": o["date"], "valeur": _num(o.get("value"))} for o in d.get("observations", [])]
    return _releve("FRED" + (" (ALFRED, millésime)" if avant and not extra else ""), serie,
                   f"https://fred.stlouisfed.org/series/{serie}", [x for x in pts if x["valeur"] is not None], avant,
                   debut, **extra)


async def gdpnow(serie: str = "GDPNOW", avant: date | None = None, debut: str | None = None) -> dict:
    """0.10.181 : GDPNow de la Fed d'Atlanta (nowcast de la croissance du PIB américain, trimestre en cours, en rythme
    annualisé), par FRED ; avec `avant`, le millésime ALFRED : ce que GDPNow disait ce jour-là (sans fuite).
    Une donnée d'entrée, pas une probabilité : P(seuil) demande l'erreur passée de GDPNow à la même distance de la
    publication du BEA (à mesurer avant tout usage officiel)."""
    serie = serie if serie.endswith("NOW") or serie == "GDPNOW" else "GDPNOW"
    r = await fred(serie, avant=avant, debut=debut)
    r["source"] = "GDPNow (Fed d'Atlanta), " + r["source"]
    return r


NOWCAST_INFLATION = Path("registre") / "nowcast-inflation.csv"


async def nowcast_inflation(mesure: str = "CPI", genre: str = "variation_mensuelle", avant: date | None = None) -> dict:
    """0.10.181 : nowcasts d'inflation de la Fed de Cleveland, relevés chaque jour par collecte_nowcast_inflation.py ;
    avec `avant`, seulement les relevés antérieurs ou égaux à cette date (nos propres millésimes, sans fuite)."""
    import csv as _csv
    if not NOWCAST_INFLATION.exists():
        raise ErreurSource("aucun relevé du nowcast d'inflation (collecte pas encore lancée)")
    m = mesure.strip().lower()
    pts = []
    for x in _csv.DictReader(NOWCAST_INFLATION.open(encoding="utf-8")):
        if avant and x["releve_le"] > avant.isoformat():
            continue
        g, _, mes = x["mesure"].lower().partition(":")
        if mes.strip() != m or g != genre.lower():           # « CPI » ne prend pas « Core CPI »
            continue
        pts.append({"date": x["releve_le"], "valeur": float(x["valeur"]), "titre": f"{x['periode']} — {x['mesure']}"})
    return _releve("Nowcast d'inflation (Fed de Cleveland, relevés quotidiens du bot)", mesure,
                   "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting", pts, avant)


async def banque_mondiale(pays: str, indicateur: str, avant: date | None = None) -> dict:
    d = await _get(f"https://api.worldbank.org/v2/country/{pays}/indicator/{indicateur}",
                   {"format": "json", "per_page": 500})
    lignes = d[1] if isinstance(d, list) and len(d) > 1 and d[1] else []
    # Une valeur annuelle n'est publiée qu'après l'année : bornée, on ne garde que les années closes avant `avant`.
    pts = [{"date": f"{x['date']}-12-31", "valeur": _num(x.get("value"))} for x in lignes if _num(x.get("value")) is not None]
    titre = (lignes[0].get("indicator") or {}).get("value", indicateur) if lignes else indicateur
    # Indicateurs du Développement dans le monde : l'année N paraît vers juillet de N+1 (≈ 200 jours après le 31/12).
    return _releve("Banque mondiale", f"{titre} — {pays}",
                   f"https://data.worldbank.org/indicator/{indicateur}?locations={pays}", pts, avant, retard=200,
                   revisions="valeurs actuelles, sans millésime : révisions possibles")


async def bce(cle: str, avant: date | None = None) -> dict:
    """Portail de données de la BCE (SDMX), ex. « EXR/D.USD.EUR.SP00.A » (flux/clé)."""
    flux, _, k = cle.partition("/")
    p = {"format": "csvdata"}
    if avant:
        p["endPeriod"] = avant.isoformat()
    t = await _get(f"https://data-api.ecb.europa.eu/service/data/{flux}/{k}", p, json_=False)
    pts = []
    for r in csv.DictReader(io.StringIO(t)):
        per, j = str(r.get("TIME_PERIOD") or ""), None
        m = re.fullmatch(r"(\d{4})-?Q([1-4])", per)
        if m:                                        # trimestre : connu ≈ 60 jours après sa fin
            fin_t = date(int(m.group(1)), 3 * int(m.group(2)), 1) + timedelta(days=31)
            j, pub = date(int(m.group(1)), 3 * int(m.group(2)) - 2, 1).isoformat(), (fin_t + timedelta(days=60)).isoformat()
        else:
            j = _jour(per)
            if j is None:
                continue
            jours_ = {10: 1, 7: 35, 4: 400}.get(len(per), 1)   # jour : le lendemain ; mois : +35 j ; année : +400 j
            pub = (date.fromisoformat(j) + timedelta(days=jours_)).isoformat()
        pts.append({"date": j, "valeur": _num(r.get("OBS_VALUE")), "publie_le": pub})
    return _releve("BCE", cle, f"https://data.ecb.europa.eu/data/datasets/{flux}/{cle.replace('/', '.')}",
                   [x for x in pts if x["date"] and x["valeur"] is not None], avant,
                   revisions="publication estimée selon la fréquence (jour +1, mois +35, trimestre +60 après la fin)")


RETARD_MOIS_EUROSTAT = {"migr_asyappctzm": 90}


async def eurostat(jeu: str, filtres: dict | None = None, avant: date | None = None) -> dict:
    """Eurostat (JSON-stat). Les filtres doivent réduire toutes les dimensions sauf le temps à une seule valeur."""
    p = {"format": "JSON", "lang": "en", **{k: v for k, v in (filtres or {}).items()}}
    d = await _get(f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{jeu}", p)
    ids, tailles = d.get("id") or [], d.get("size") or []
    if not ids or "time" not in ids:
        raise RuntimeError("Eurostat : réponse sans dimension temporelle")
    trop = [i for i, n in zip(ids, tailles) if i != "time" and n > 1]
    if trop:
        raise RuntimeError(f"Eurostat : filtres insuffisants, dimensions à plusieurs valeurs : {', '.join(trop)}")
    temps = d["dimension"]["time"]["category"]["index"]
    valeurs = d.get("value") or {}
    pts = []
    for periode, i in temps.items():
        v = valeurs.get(str(i)) if isinstance(valeurs, dict) else (valeurs[i] if i < len(valeurs) else None)
        j = _jour(periode.replace("-Q", "Q").replace("M", "-").replace("Q1", "-03").replace("Q2", "-06").replace("Q3", "-09")
                  .replace("Q4", "-12"))
        if j and _num(v) is not None:
            # 0.8.0 (audit M-05) : connu ≈ 60 j après le début du mois (mois, ou dernier mois du trimestre), ≈ 450 j
            # après le début d'une année.
            # 2026-11-30 (relecture) : demandes d'asile mensuelles visibles environ 90 j après le début du mois
            retard_ = 450 if re.fullmatch(r"\d{4}", periode) else RETARD_MOIS_EUROSTAT.get(jeu, 60)
            pts.append({"date": j, "valeur": _num(v),
                        "publie_le": (date.fromisoformat(j) + timedelta(days=retard_)).isoformat()})
    return _releve("Eurostat", f"{d.get('label', jeu)} {json.dumps(filtres or {}, ensure_ascii=False)}",
                   f"https://ec.europa.eu/eurostat/databrowser/view/{jeu}/default/table", pts, avant)


async def tresor(jeu: str, champ: str, filtre: str | None = None, avant: date | None = None) -> dict:
    """Treasury FiscalData, ex. jeu « v2/accounting/od/avg_interest_rates », champ « avg_interest_rate_amt »."""
    f = [x for x in [filtre, f"record_date:lte:{avant.isoformat()}" if avant else None] if x]
    p = {"fields": f"record_date,{champ}", "sort": "-record_date", "page[size]": 5000}
    if f:
        p["filter"] = ",".join(f)
    d = await _get(f"https://api.fiscaldata.treasury.gov/services/api/fiscal_service/{jeu.strip('/')}", p)
    pts = [{"date": x.get("record_date"), "valeur": _num(x.get(champ))} for x in d.get("data", [])]
    return _releve("U.S. Treasury FiscalData", f"{jeu} · {champ}" + (f" · {filtre}" if filtre else ""),
                   "https://fiscaldata.treasury.gov/datasets/", [x for x in pts if x["valeur"] is not None], avant,
                   retard=15, revisions="valeurs actuelles, sans millésime : révisions possibles")


async def bls(serie: str, avant: date | None = None) -> dict:
    corps = {"seriesid": [serie]}
    if os.environ.get("BLS_API_KEY"):
        corps["registrationkey"] = os.environ["BLS_API_KEY"]
        corps.update(startyear=str((avant or date.today()).year - 19), endyear=str((avant or date.today()).year))
    async with httpx.AsyncClient(timeout=DELAI, headers={"User-Agent": AGENT}) as c:
        r = await c.post("https://api.bls.gov/publicAPI/v2/timeseries/data/", json=corps)
        r.raise_for_status()
        # 0.10.1 : la réponse du BLS contient parfois des caractères de contrôle dans ses messages (sonde du 10/11).
        d = json.loads(r.text, strict=False)
    if d.get("status") and d["status"] != "REQUEST_SUCCEEDED":     # 0.10.94 : quota, série inconnue… dit, pas « vide »
        raise ErreurSource(f"BLS {d['status']} : {' '.join(map(str, d.get('message') or []))[:240]}")
    series = (d.get("Results") or {}).get("series") or []
    pts = []
    for x in (series[0].get("data") if series else []) or []:
        per = x.get("period", "")
        if per.startswith("M") and per != "M13":
            pts.append({"date": f"{x['year']}-{per[1:]}-01", "valeur": _num(x.get("value"))})
    # Le mois M paraît vers le milieu de M+1 : ≈ 45 jours après le 1er du mois.
    return _releve("U.S. Bureau of Labor Statistics", serie, f"https://data.bls.gov/timeseries/{serie}",
                   [x for x in pts if x["valeur"] is not None], avant, retard=45,
                   revisions="valeurs actuelles, sans millésime : révisions possibles (FRED/ALFRED les a)")


async def census_eits(programme: str, categorie: str, type_donnee: str, ajuste: str = "yes",
                      avant: date | None = None) -> dict:
    """0.10.93 : U.S. Census Bureau, indicateurs économiques mensuels (Economic Indicators Time Series, API publique).
    programme : marts (ventes au détail), resconst (mises en chantier, permis), ressales (ventes de logements neufs),
    vip (dépenses de construction), advm3 (biens durables), mtis (stocks et ventes), ftd (commerce extérieur).
    Clé facultative (CENSUS_API_KEY ; sans clé, quota réduit par adresse IP). Valeurs actuelles, sans millésime :
    les révisions sont possibles ; un mois M paraît vers le milieu de M+1, d'où un retard de 45 jours."""
    prog = re.sub(r"[^a-z0-9]", "", str(programme).lower())
    p = {"get": "cell_value,time_slot_id,data_type_code,category_code,seasonally_adj", "for": "us:*",
         "time": "from 2000", "category_code": categorie, "data_type_code": type_donnee,
         "seasonally_adj": "yes" if str(ajuste).lower() in ("yes", "oui", "true", "1") else "no"}
    if os.environ.get("CENSUS_API_KEY"):
        p["key"] = os.environ["CENSUS_API_KEY"]
    d = await _get(f"https://api.census.gov/data/timeseries/eits/{prog}", p)
    tete, lignes = (d[0], d[1:]) if isinstance(d, list) and d else ([], [])
    i_v, i_t = (tete.index("cell_value"), tete.index("time")) if "cell_value" in tete and "time" in tete else (None, None)
    pts = []
    for x in lignes if i_v is not None else []:
        j = _jour(x[i_t])
        v = _num(x[i_v])
        if j and v is not None:
            pts.append({"date": j, "valeur": v})
    return _releve("U.S. Census Bureau (Economic Indicators)", f"{prog} · {categorie} · {type_donnee} · ajusté {p['seasonally_adj']}",
                   f"https://www.census.gov/econ/currentdata/dbsearch?programCode={prog.upper()}", pts, avant, retard=45,
                   revisions="valeurs actuelles, sans millésime : révisions possibles")


# 2026-11-30 (osint-globe, décision de l'auteur à 12 h 13) : cours officiels absents de DBnomics ; formats vus par la
# sonde du 30/11 (run 46407935863). Cours fixés la veille de leur date d'effet, jamais révisés ; relecture « prêt ».
def lire_cbr(xml: str) -> list[dict]:
    import xml.etree.ElementTree as ET
    out = []
    for r in ET.fromstring(xml).iter("Record"):          # chaîne telle quelle : l'encodage annoncé est ignoré
        try:
            j = datetime.strptime(r.get("Date"), "%d.%m.%Y").date().isoformat()
            v = float(r.findtext("Value").replace(",", ".")) / float(r.findtext("Nominal") or 1)
            out.append({"date": j, "valeur": round(v, 4)})
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def lire_nbu(lignes: list) -> list[dict]:
    out = []
    for x in lignes or []:
        try:
            j = datetime.strptime(x["exchangedate"], "%d.%m.%Y").date().isoformat()
            pub = datetime.strptime(x.get("calcdate") or x["exchangedate"], "%d.%m.%Y").date().isoformat()
            v = x["rate_per_unit"] if x.get("rate_per_unit") is not None else x["rate"]
            out.append({"date": j, "valeur": float(v), "publie_le": min(pub, j)})
        except (KeyError, TypeError, ValueError):
            continue
    return out


async def cours_officiel(banque: str = "cbr", devise: str = "USD", debut: str = "2015-01-01",
                         avant: date | None = None) -> dict:
    """Cours officiel d'une devise : Banque de Russie (roubles pour 1 unité) ou Banque nationale d'Ukraine (hryvnias)."""
    devise = (devise or "USD").upper()
    banque = (banque or "").lower()
    if banque not in ("cbr", "nbu"):
        raise ErreurSource(f"banque inconnue : {banque} (cbr ou nbu)")
    fin = (avant or date.today()) + timedelta(days=4)          # cours déjà publiés pour les jours suivants ; bornés ensuite
    try:
        d0 = date.fromisoformat(debut)
    except (TypeError, ValueError):
        raise ErreurSource(f"date de début illisible : {debut}") from None
    if banque == "nbu":
        url = "https://bank.gov.ua/NBU_Exchange/exchange_site"
        d = await _get(url, {"start": d0.strftime("%Y%m%d"), "end": fin.strftime("%Y%m%d"), "valcode": devise.lower(),
                             "sort": "exchangedate", "order": "asc", "json": ""})
        return _releve("Banque nationale d'Ukraine", f"cours officiel {devise}/UAH", "https://bank.gov.ua/en/markets/exchangerates",
                       lire_nbu(d), avant, debut)
    jour = await _get("https://www.cbr.ru/scripts/XML_daily.asp", json_=False)
    m = re.search(r'<Valute ID="(R\w+)">(?:(?!</Valute>).)*?<CharCode>' + re.escape(devise) + "</CharCode>", jour, re.S)
    if not m:
        raise ErreurSource(f"devise inconnue de la Banque de Russie : {devise}")
    xml = await _get("https://www.cbr.ru/scripts/XML_dynamic.asp", {"date_req1": d0.strftime("%d/%m/%Y"),
                     "date_req2": fin.strftime("%d/%m/%Y"), "VAL_NM_RQ": m.group(1)}, json_=False)
    return _releve("Banque de Russie", f"cours officiel {devise}/RUB", "https://www.cbr.ru/eng/currency_base/",
                   lire_cbr(xml), avant, debut)


# 2026-11-30, 13 h 30 (décision de l'auteur : élargir les sources avant que les questions n'arrivent) ; formats vus par
# la sonde du 30/11 (run 46419489274), robots.txt autorisé pour chacune.
async def rancongiciels(pays: str | None = None, groupe: str | None = None, avant: date | None = None) -> dict:
    """Victimes revendiquées sur les sites de fuite des groupes de rançongiciels (ransomware.live). Organisations
    seulement ; aucune description gardée (elles citent des données volées)."""
    if groupe:
        url = f"https://api.ransomware.live/v2/groupvictims/{groupe.strip().lower()}"
    elif pays:
        url = f"https://api.ransomware.live/v2/countryvictims/{pays.strip().upper()[:2]}"
    else:
        url = "https://api.ransomware.live/v2/recentvictims"
    d = await _get(url)
    if not isinstance(d, list):
        raise ErreurSource(f"ransomware.live : réponse inattendue ({type(d).__name__})")
    pts = []
    for v in d:
        if not isinstance(v, dict):
            continue
        j = _jour(v.get("discovered") or v.get("published"))     # date de la revendication, jamais celle de l'attaque
        if j:
            pts.append({"date": j, "valeur": None,
                        "titre": f"{v.get('group_name') or '?'} · {v.get('country') or '?'} · {v.get('activity') or '?'} · "
                                 f"{(v.get('post_title') or '')[:80]}"})
    cible = f"groupe {groupe}" if groupe else f"pays {pays.upper()[:2]}" if pays else "dernières victimes"
    return _releve("ransomware.live", f"victimes revendiquées par des rançongiciels · {cible}", "https://www.ransomware.live/",
                   pts, avant)


async def epss(cve: str, avant: date | None = None) -> dict:
    """Probabilité d'exploitation d'une faille dans les 30 jours (FIRST EPSS), avec son historique récent."""
    d = await _get("https://api.first.org/data/v1/epss", {"cve": cve.strip().upper(), "scope": "time-series"})
    pts = []
    for x in (d.get("data") or []) if isinstance(d, dict) else []:
        if not isinstance(x, dict):
            continue
        for y in [x] + [t for t in (x.get("time-series") or []) if isinstance(t, dict)]:
            try:
                pts.append({"date": _jour(y["date"]), "valeur": float(y["epss"]),
                            "titre": f"centile {float(y.get('percentile') or 0):.3f}"})
            except (KeyError, TypeError, ValueError):
                continue
    uniques = {p["date"]: p for p in pts if p["date"]}
    return _releve("FIRST EPSS", f"probabilité d'exploitation à 30 jours · {cve.upper()}", "https://www.first.org/epss/",
                   list(uniques.values()), avant)


async def meteo_spatiale(mesure: str = "kp", avant: date | None = None) -> dict:
    """NOAA SWPC : indice Kp observé (7 derniers jours, par 3 heures) ou alertes émises (codes ALT, résumés SUM) ;
    les veilles et avertissements (prévisions officielles) sont exclus."""
    if (mesure or "kp").lower() == "alertes":
        d = await _get("https://services.swpc.noaa.gov/products/alerts.json")
        pts = []
        for a in d if isinstance(d, list) else []:
            if not isinstance(a, dict):
                continue
            msg = str(a.get("message") or "")
            code = re.search(r"Message Code:\s*(\w+)", msg)
            if not code or not code.group(1).startswith(("ALT", "SUM")):
                continue
            ligne = next((l.strip() for l in msg.splitlines() if l.strip().upper().startswith(("ALERT", "CONTINUED ALERT",
                                                                                               "SUMMARY", "EXTENDED"))), "")
            pts.append({"date": _jour(a.get("issue_datetime")), "valeur": None, "titre": f"{code.group(1)} : {ligne[:120]}"})
        return _releve("NOAA SWPC", "alertes de météo spatiale émises (hors prévisions)",
                       "https://www.swpc.noaa.gov/products/alerts-watches-and-warnings", [p for p in pts if p["date"]], avant)
    d = await _get("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json")
    jours: dict[str, float] = {}
    for x in d if isinstance(d, list) else []:
        try:
            j, k = _jour(x["time_tag"]), float(x["Kp"])
        except (KeyError, TypeError, ValueError):
            continue
        if j:
            jours[j] = max(jours.get(j, 0.0), k)
    pts = [{"date": j, "valeur": k, "titre": "Kp maximal du jour"} for j, k in sorted(jours.items())]
    return _releve("NOAA SWPC", "indice planétaire Kp observé, maximum par jour (7 derniers jours)",
                   "https://www.swpc.noaa.gov/products/planetary-k-index", pts, avant)


async def fec(candidat: str, avant: date | None = None) -> dict:
    """Commission électorale fédérale américaine : fonds levés par cycle (cumul), dépenses, trésorerie. Clé publique de
    démonstration si FEC_API_KEY est absente. Délais de dépôt jusqu'à 31 jours (fin d'année, semestriels) : 31 jours de
    retard (relecture du 2026-11-30). Les totaux des cycles passés incluent les corrections déposées plus tard."""
    cle = os.environ.get("FEC_API_KEY", "").strip() or "DEMO_KEY"
    r = await _get("https://api.open.fec.gov/v1/candidates/search/", {"q": candidat, "api_key": cle, "per_page": 5,
                                                                      "sort": "-receipts"})
    if not isinstance(r, dict) or r.get("error"):
        raise ErreurSource(f"FEC : réponse d'erreur ({str(r.get('error') if isinstance(r, dict) else r)[:120]})")
    res = [c for c in (r.get("results") or []) if isinstance(c, dict) and c.get("candidate_id")]
    cands = [c for c in res if c.get("has_raised_funds")] or res
    if not cands:
        raise ErreurSource(f"candidat introuvable à la FEC : {candidat}")
    c = cands[0]
    t = await _get(f"https://api.open.fec.gov/v1/candidate/{c['candidate_id']}/totals/", {"api_key": cle, "per_page": 20})
    if not isinstance(t, dict) or t.get("error"):
        raise ErreurSource("FEC : réponse d'erreur sur les totaux")
    pts = []
    for x in [y for y in (t.get("results") or []) if isinstance(y, dict)]:
        j = _jour(x.get("coverage_end_date"))
        if j and x.get("receipts") is not None:
            pts.append({"date": j, "valeur": float(x["receipts"]),
                        "titre": f"cycle {x.get('cycle')} : levés {x.get('receipts')}, dépensés {x.get('disbursements')}, "
                                 f"trésorerie {x.get('last_cash_on_hand_end_period')}"})
    return _releve("FEC (OpenFEC)", f"fonds levés · {c.get('name')} ({c.get('office_full')}, {c['candidate_id']})",
                   f"https://www.fec.gov/data/candidate/{c['candidate_id']}/", pts, avant, retard=31)


async def alertes_israel(avant: date | None = None) -> dict:
    """Alertes de la défense passive en Israël, historique récent, par jour (Tzeva Adom, application privée qui relaie
    les alertes officielles ; le site officiel bloque l'accès hors d'Israël). Exercices exclus."""
    d = await _get("https://api.tzevaadom.co.il/alerts-history")
    jours: dict[str, list] = {}
    for g in d if isinstance(d, list) else []:
        for a in (g.get("alerts") or []) if isinstance(g, dict) else []:
            if not isinstance(a, dict) or a.get("isDrill"):
                continue
            try:
                j = datetime.fromtimestamp(int(a["time"]), timezone.utc).date().isoformat()
            except (KeyError, TypeError, ValueError, OSError):
                continue
            jours.setdefault(j, []).append(a)
    pts = [{"date": j, "valeur": float(len(al)),
            "titre": f"{len(al)} alertes, codes de menace {sorted({a.get('threat') for a in al}, key=str)}, "
                     f"{len({c for a in al for c in a.get('cities') or []})} localités"} for j, al in sorted(jours.items())]
    return _releve("Tzeva Adom", "alertes de défense passive en Israël par jour (hors exercices)",
                   "https://www.tzevaadom.co.il/", pts, avant)


# 2026-12-19 (« Branche ce que tu peux », 18 h 15 ; boîtes à outils UNISHKA) : cas de maladies animales réglementées en
# Angleterre (APHA/Défra), lus dans l'API de recherche de gov.uk (robots.txt de www.gov.uk : permis, sonde du 19/12).
_MOIS_EN = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], 1)}
_REF_CAS = re.compile(r"\(([A-Z]{2,4}) ?(\d{4}/\d+)\)")   # « (AIV2026/44) » ou « (AIV 2026/48) »
_DATE_CAS = re.compile(r"\bon (\d{1,2}) (" + "|".join(_MOIS_EN) + r") (20\d\d)\b", re.I)


def lire_cas_animaux(d: dict) -> list[dict]:
    """Cas confirmés (une référence de cas, ex. AIV2026/44, dans le titre) ; zones et déclarations écartées. Date = date
    de confirmation écrite dans la description (« on 11 December 2026 »), sinon date de publication."""
    pts = []
    for x in (d or {}).get("results") or []:
        t, desc = str(x.get("title") or ""), str(x.get("description") or "")
        ref = _REF_CAS.search(t)
        if not ref:
            continue
        m = _DATE_CAS.search(desc)
        j = (f"{m.group(3)}-{_MOIS_EN[m.group(2).lower()]:02d}-{int(m.group(1)):02d}" if m
             else str(x.get("public_timestamp") or "")[:10])
        if not j:
            continue
        bas = desc.lower()
        genre = ("volailles commerciales" if "commercial poultry" in bas else "autres oiseaux captifs"
                 if "captive birds" in bas else "volailles" if "poultry" in bas else "non précisé")
        souche = (re.search(r"\bH\d+N\d+\b", desc) or re.search(r"\bH\d+N\d+\b", t))
        cle = f"{ref.group(1)}{ref.group(2)}"
        # publié le : jamais avant la mise en ligne (un cas confirmé le 11 et publié le 12 n'est pas lisible le 11)
        pub = max(j, str(x.get("public_timestamp") or "")[:10] or j)
        pts.append({"cle": cle, "date": j, "publie_le": pub, "valeur": 1.0,
                    "titre": f"{cle} : {t.split(' (')[0]} ; {genre}" + (f" ; {souche.group(0)}" if souche else "")})
    uniques = {}
    for p in sorted(pts, key=lambda p: p["publie_le"]):          # une seule ligne par référence de cas
        uniques.setdefault(p.pop("cle"), p)
    return sorted(uniques.values(), key=lambda p: p["date"])


async def maladies_animales_angleterre(maladie: str = "bird-flu", avant: date | None = None) -> dict:
    d = await _get("https://www.gov.uk/api/search.json",
                   params={"filter_format": "animal_disease_case", "filter_disease_type": maladie or "bird-flu",
                           "count": 1000, "order": "-public_timestamp",
                           "fields": "title,description,public_timestamp,link"})
    extra = {}
    if isinstance(d, dict) and int(d.get("total") or 0) > len(d.get("results") or []):
        extra = {"tronque": True, "total": int(d["total"])}            # au-delà de 1 000 pages : compte incomplet
    return _releve("APHA / Défra (gov.uk)", f"cas confirmés en Angleterre : {maladie} (un point par cas, date de "
                   "confirmation ; référence, lieu, volailles ou autres oiseaux captifs, souche)",
                   "https://www.gov.uk/animal-disease-cases-england", lire_cas_animaux(d), avant, **extra)


# 2026-12-19 (« Branche ce que tu peux ») : alertes santé-météo de l'UKHSA (froid, chaleur), par région d'Angleterre.
# Adresse du tableau de bord (robots.txt : « Allow: / ») ; état présent seulement : l'historique est collecté chaque
# nuit dans les séries publiques (ukhsa_cold_*, ukhsa_heat_*).
NIVEAUX_UKHSA = {"green": 0, "yellow": 1, "amber": 2, "red": 3}


def lire_alertes_ukhsa(d) -> list[dict]:
    pts = []
    for x in d if isinstance(d, list) else []:
        st = str(x.get("status") or "")
        if st.lower() not in NIVEAUX_UKHSA:
            continue
        pts.append({"date": _jour(x.get("refresh_date")) or "", "valeur": float(NIVEAUX_UKHSA[st.lower()]),
                    "titre": f"{x.get('geography_name')} ({x.get('geography_code')}) : {st} (mis à jour le "
                             f"{x.get('refresh_date')})"})
    return [p for p in pts if p["date"]]


async def alertes_sante_uk(type_alerte: str = "cold", avant: date | None = None) -> dict:
    if avant is not None and avant < datetime.now(timezone.utc).date():
        raise ErreurSource("alertes_sante_uk : état présent seulement (historique : séries publiques ukhsa_*)")
    t = "heat" if str(type_alerte).lower().startswith(("heat", "chal")) else "cold"
    d = await _get(f"https://ukhsa-dashboard.data.gov.uk/api/proxy/alerts/v1/{t}")
    pts = lire_alertes_ukhsa(d)
    n = sum(1 for p in pts if p["valeur"] >= 1)
    return _releve("UKHSA", f"alertes santé-météo ({'froid' if t == 'cold' else 'chaleur'}) par région d'Angleterre : "
                   f"0 vert, 1 jaune, 2 orange, 3 rouge ; {n} région(s) sur {len(pts)} en alerte",
                   f"https://ukhsa-dashboard.data.gov.uk/weather-health-alerts/{t}", pts, None)


# 2026-12-19 : missiles et drones lancés contre l'Ukraine, totaux par jour (collecte_missiles.py, jeu Kaggle de
# P. Ivaniuk d'après l'armée de l'air ukrainienne, CC BY-NC-SA 4.0). Lu dans le registre ; `vu_le` borne la lecture.
MISSILES = Path("registre") / "missiles-ukraine.csv"


def lire_missiles(lignes: list[dict], famille: str = "total", mesure: str = "lances") -> list[dict]:
    col = "abattus" if str(mesure).lower().startswith(("abat", "destr", "intercept")) else "lances"
    f = famille if famille in ("drones", "missiles", "reconnaissance", "total", "bilan_national") else "total"
    return [{"date": r["jour"], "publie_le": r.get("vu_le") or r["jour"], "valeur": float(r[col])}
            for r in lignes if r.get("famille") == f and r.get(col) not in (None, "")]


async def missiles_ukraine(famille: str = "total", mesure: str = "lances", avant: date | None = None) -> dict:
    import csv as _csv
    if not MISSILES.exists():
        raise ErreurSource("missiles_ukraine : fichier absent (registre/missiles-ukraine.csv)")
    pts = lire_missiles(list(_csv.DictReader(MISSILES.open(encoding="utf-8"))), famille, mesure)
    return _releve("Armée de l'air ukrainienne, via Kaggle (P. Ivaniuk, CC BY-NC-SA 4.0)",
                   f"{'drones' if famille == 'drones' else 'missiles' if famille == 'missiles' else 'missiles et drones'} "
                   f"{'abattus' if mesure.startswith(('abat', 'destr', 'intercept')) else 'lancés'} contre l'Ukraine, par jour "
                   "(jour du bilan du matin, qui couvre la nuit)",
                   "https://www.kaggle.com/datasets/piterfm/massive-missile-attacks-on-ukraine", pts, avant)


async def alertes_ukraine(avant: date | None = None) -> dict:
    """Régions d'Ukraine sous alerte aérienne en ce moment (alerts.com.ua). Pas d'historique : refusé pour une date
    passée (sinon ce serait un regard vers l'avant)."""
    if avant is not None and avant < datetime.now(timezone.utc).date():
        raise ErreurSource("alertes_ukraine : état courant seulement, pas d'historique pour une date passée")
    d = await _get("https://alerts.com.ua/api/states")
    if not isinstance(d, dict):
        raise ErreurSource("alerts.com.ua : réponse inattendue")
    pts = [{"date": _jour(x.get("changed")), "valeur": 1.0 if x.get("alert") else 0.0,
            "titre": f"{x.get('name_en')} : {'alerte en cours' if x.get('alert') else 'pas d alerte'} depuis {x.get('changed')}"}
           for x in (d.get("states") or []) if isinstance(x, dict)]
    return _releve("alerts.com.ua", "régions d'Ukraine sous alerte aérienne (état courant)", "https://alerts.com.ua/",
                   [p for p in pts if p["date"]], None)


async def unhcr(pays_origine: str | None = None, pays_asile: str | None = None, champ: str = "refugees",
                avant: date | None = None) -> dict:
    fin = (avant or date.today()).year
    p = {"limit": 100, "yearFrom": 1990, "yearTo": fin, "cf_type": "ISO"}
    if pays_origine:
        p["coo"] = pays_origine
    if pays_asile:
        p["coa"] = pays_asile
    d = await _get("https://api.unhcr.org/population/v1/population/", p)
    pts = [{"date": f"{x.get('year')}-12-31", "valeur": _num(x.get(champ))} for x in d.get("items", [])]
    # Global Trends : l'année N paraît vers la mi-juin de N+1 (≈ 170 jours).
    return _releve("UNHCR Refugee Data Finder", f"{champ} · origine {pays_origine or 'toutes'} · asile {pays_asile or 'tous'}",
                   "https://www.unhcr.org/refugee-statistics/", [x for x in pts if x["valeur"] is not None], avant,
                   retard=170)


async def fts(pays: str, annees: list[int] | None = None, avant: date | None = None) -> dict:
    """OCHA Financial Tracking Service : financement humanitaire reçu par année (pays ISO3). Totaux VIVANTS, sans
    millésime : inutilisable pour une date d'information passée (0.8.0, audit M-05)."""
    if avant is not None and avant < date.today() - timedelta(days=7):
        raise RuntimeError("FTS : totaux vivants sans millésime, refusés pour une date d'information passée")
    fin = (avant or date.today()).year
    pts = []
    for a in sorted(set(annees or range(fin - 5, fin + 1)))[-8:]:
        d = await _get("https://api.hpc.tools/v1/public/fts/flow", {"countryISO3": pays, "year": a})
        tot = ((d.get("data") or {}).get("incoming") or {}).get("fundingTotal")
        if _num(tot) is not None:
            pts.append({"date": f"{a}-12-31" if a < fin else (avant or date.today()).isoformat(), "valeur": _num(tot)})
    return _releve("OCHA FTS", f"financement humanitaire reçu (USD) · {pays}", "https://fts.unocha.org/", pts, avant)


def versions_candidates(debut: str, avant: date | None, annuelle: str) -> list[str]:
    """0.10.66 : les versions mensuelles « candidates » d'UCDP (26.0.X = les événements du mois X de 2026) qui
    prolongent la version annuelle (26.1 couvre jusqu'à fin 2025). Un mois n'est pris que si sa version était déjà
    publiée à la date limite (prudence : publiée à la fin du mois suivant), pour qu'un test rétrospectif ne lise pas
    une donnée sortie après sa date d'information. Au plus 12 mois."""
    try:
        an = 2000 + int(annuelle.split(".")[0])          # 26.1 → 2026 : la candidate couvre l'année 2026
    except Exception:
        return []
    fin = avant or date.today()
    d0 = date.fromisoformat(debut[:10]) if debut else date(an, 1, 1)
    out = []
    for m in range(1, 13):
        if date(an, m, 1) > fin:
            break
        publiee = date(an + (m + 1) // 12, (m + 1) % 12 + 1, 1)     # 1er jour du mois m+2
        if publiee > fin or date(an, m, 28) < d0:
            continue
        out.append(f"{an % 100}.0.{m}")
    return out


# 0.10.94 (sonde du 2026-11-14 : « 400 Bad Request » pour Country=Sudan) : le filtre Country de l'API UCDP attend le
# code numérique Gleditsch et Ward, pas un nom. Table des pays les plus fréquents dans les questions ; un code numérique
# ou une liste « 625,626 » passe tel quel ; un nom inconnu lève une erreur explicite.
CODES_GW = {
    "usa": 2, "united states": 2, "canada": 20, "haiti": 41, "mexico": 70, "guatemala": 90, "honduras": 91,
    "el salvador": 92, "nicaragua": 93, "colombia": 100, "venezuela": 101, "ecuador": 130, "peru": 135, "brazil": 140,
    "bolivia": 145, "chile": 155, "argentina": 160, "united kingdom": 200, "uk": 200, "france": 220, "germany": 255,
    "poland": 290, "serbia": 345, "kosovo": 347, "moldova": 359, "russia": 365, "ukraine": 369, "belarus": 370,
    "armenia": 371, "georgia": 372, "azerbaijan": 373, "senegal": 433, "benin": 434, "mali": 432, "niger": 436,
    "burkina faso": 439, "ghana": 452, "togo": 461, "cameroon": 471, "nigeria": 475, "central african republic": 482,
    "chad": 483, "dr congo": 490, "democratic republic of the congo": 490, "drc": 490, "uganda": 500, "kenya": 501,
    "tanzania": 510, "burundi": 516, "rwanda": 517, "somalia": 520, "djibouti": 522, "ethiopia": 530, "eritrea": 531,
    "angola": 540, "mozambique": 541, "zimbabwe": 552, "south africa": 560, "madagascar": 580, "morocco": 600,
    "algeria": 615, "tunisia": 616, "libya": 620, "sudan": 625, "south sudan": 626, "iran": 630, "turkey": 640,
    "turkiye": 640, "iraq": 645, "egypt": 651, "syria": 652, "lebanon": 660, "israel": 666, "palestine": 666,
    "saudi arabia": 670, "yemen": 678, "afghanistan": 700, "tajikistan": 702, "kyrgyzstan": 703, "uzbekistan": 704,
    "kazakhstan": 705, "china": 710, "north korea": 731, "south korea": 732, "japan": 740, "india": 750,
    "pakistan": 770, "bangladesh": 771, "myanmar": 775, "burma": 775, "sri lanka": 780, "nepal": 790,
    "thailand": 800, "philippines": 840, "indonesia": 850,
}


def code_gw(pays) -> str:
    t = str(pays).strip()
    if re.fullmatch(r"\d+(,\d+)*", t):
        return t
    k = re.sub(r"\s+", " ", t.lower().replace("’", "'"))
    if k in CODES_GW:
        return str(CODES_GW[k])
    raise ErreurSource(f"UCDP : pays « {t} » sans code Gleditsch-Ward connu (donner le code numérique)")


async def ucdp(pays: str | None = None, debut: str = "2015-01-01", version: str | None = None,
               avant: date | None = None) -> dict:
    """UCDP GED (événements de violence, morts estimés). Exige UCDP_TOKEN (en-tête x-ucdp-access-token ; 5 000 requêtes
    par jour, chaque page compte, erreurs comprises) ; sauté sans lui. 0.10.66 : la version annuelle, prolongée par les
    versions candidates mensuelles (moins vérifiées, marquées « [candidat] »)."""
    jeton = _cle("UCDP_TOKEN")
    v = version or os.environ.get("UCDP_VERSION") or "26.1"   # 0.10.65 : version donnée par UCDP avec la clé
    p = {"pagesize": 1000, "StartDate": debut, "EndDate": (avant or date.today()).isoformat()}
    if pays:
        p["Country"] = code_gw(pays)
    pts = []

    async def lire(ver: str, marque: str = "") -> None:
        page, url = 0, f"https://ucdpapi.pcr.uu.se/api/gedevents/{ver}"
        while url and page < 5:
            d = await _get(url, p if page == 0 else None, {"x-ucdp-access-token": jeton})
            for x in d.get("Result", []):
                pts.append({"date": _jour(x.get("date_start")), "valeur": _num(x.get("best")),
                            "titre": f"{marque}{x.get('conflict_name', '')} — {x.get('where_coordinates', '')}"})
            url, page = d.get("NextPageUrl") or None, page + 1
    await lire(v)
    candidates = []
    if not version and os.environ.get("UCDP_CANDIDAT", "1") not in ("0", "non", "false"):
        for vc in versions_candidates(debut, avant, v):
            try:
                await lire(vc, "[candidat] ")
                candidates.append(vc)
            except Exception:
                break                    # version pas encore publiée (ou indisponible) : on s'arrête là
    r = _releve("UCDP GED", f"événements de violence organisée · {pays or 'tous pays'}"
                + (f" (annuelle {v} + candidates {', '.join(candidates)})" if candidates else f" (version {v})"),
                "https://ucdp.uu.se/", pts, avant, debut)
    return r


# --------------------------------------------------------------------------- événements datés (comptables aussi)

async def usgs_seismes(magnitude_min: float = 6.0, debut: str = "1990-01-01", latitude: float | None = None,
                       longitude: float | None = None, rayon_km: float | None = None, avant: date | None = None) -> dict:
    p = {"format": "geojson", "starttime": debut, "endtime": (avant or date.today()).isoformat(),
         "minmagnitude": magnitude_min, "limit": 20000, "orderby": "time-asc"}
    if latitude is not None and longitude is not None and rayon_km:
        p.update(latitude=latitude, longitude=longitude, maxradiuskm=rayon_km)
    d = await _get("https://earthquake.usgs.gov/fdsnws/event/1/query", p)
    pts = []
    for f in d.get("features", []):
        pr = f.get("properties") or {}
        t = datetime.fromtimestamp((pr.get("time") or 0) / 1000, tz=timezone.utc).date().isoformat()
        pts.append({"date": t, "valeur": _num(pr.get("mag")), "titre": pr.get("place"), "url": pr.get("url")})
    return _releve("USGS", f"séismes de magnitude ≥ {magnitude_min}", "https://earthquake.usgs.gov/", pts, avant, debut)


async def gdacs(types: str = "EQ;TC;FL;VO;DR;WF;TS", debut: str | None = None, alerte: str = "Orange;Red",
                avant: date | None = None) -> dict:
    fin = avant or date.today()
    p = {"eventlist": types.replace(",", ";"), "fromDate": debut or (fin - timedelta(days=365)).isoformat(),
         "toDate": fin.isoformat(), "alertlevel": alerte.replace(",", ";")}
    d = await _get("https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH", p)
    pts = []
    for f in d.get("features", []):
        pr = f.get("properties") or {}
        pts.append({"date": _jour(pr.get("fromdate")), "valeur": None,
                    "titre": f"{pr.get('eventtype')} {pr.get('alertlevel')} — {pr.get('name') or pr.get('description')}"
                             f" ({pr.get('country') or ''})",
                    "url": (pr.get("url") or {}).get("report") if isinstance(pr.get("url"), dict) else pr.get("url")})
    return _releve("GDACS (ONU / Commission européenne, JRC)", f"alertes {alerte} · {types}", "https://www.gdacs.org/",
                   pts, avant, p["fromDate"])


async def eonet(categorie: str | None = None, jours: int = 60, avant: date | None = None) -> dict:
    p = {"status": "all", "days": jours}
    if avant:
        p = {"status": "all", "start": (avant - timedelta(days=jours)).isoformat(), "end": avant.isoformat()}
    if categorie:
        p["category"] = categorie
    d = await _get("https://eonet.gsfc.nasa.gov/api/v3/events", p)
    pts = []
    for e in d.get("events", []):
        g = e.get("geometry") or [{}]
        src = e.get("sources") or [{}]
        pts.append({"date": _jour(g[0].get("date")), "valeur": None, "titre": e.get("title"), "url": src[0].get("url")})
    return _releve("NASA EONET", f"événements naturels · {categorie or 'toutes catégories'}",
                   "https://eonet.gsfc.nasa.gov/", pts, avant)


async def federal_register(terme: str, type_doc: str | None = None, avant: date | None = None) -> dict:
    p = {"conditions[term]": terme, "order": "newest", "per_page": 100,
         "fields[]": ["title", "publication_date", "html_url", "abstract", "type"]}
    if type_doc:
        p["conditions[type][]"] = type_doc
    if avant:
        p["conditions[publication_date][lte]"] = avant.isoformat()
    d = await _get("https://www.federalregister.gov/api/v1/documents.json", p)
    pts = [{"date": x.get("publication_date"), "valeur": None, "titre": f"[{x.get('type')}] {x.get('title')}",
            "url": x.get("html_url"), "extrait": (x.get("abstract") or "")[:300]} for x in d.get("results", [])]
    return _releve("Federal Register (États-Unis)", f"documents « {terme} »", "https://www.federalregister.gov/", pts, avant)


async def firms(pays: str, jours: int = 10, capteur: str = "VIIRS_SNPP_NRT", avant: date | None = None) -> dict:
    """NASA FIRMS : nombre de détections de feux actifs par jour (pays ISO3 ou ISO2, 1 à 10 jours).

    0.10.211 : l'API « country » de FIRMS répond « 400 Invalid API call » à tout appel (sonde du 2026-11-16) ; on lit
    le registre registre/feux.csv, rempli deux fois par jour par collecte_feux.py (détections mondiales rattachées
    aux pays). Le paramètre « capteur » est gardé pour compatibilité ; le registre suit l'ordre de préférence du
    collecteur."""
    _cle("FIRMS_MAP_KEY")
    jours = max(1, min(10, int(jours)))
    code = str(pays or "").strip().upper()
    if len(code) == 3:
        try:
            table = await _get("https://raw.githubusercontent.com/datasets/country-codes/main/data/country-codes.csv",
                               json_=False)
            code = next((x["ISO3166-1-Alpha-2"].strip() for x in csv.DictReader(io.StringIO(table))
                         if (x.get("ISO3166-1-Alpha-3") or "").strip() == code), code)
        except Exception:
            pass
    reg, lus = Path("registre") / "feux.csv", Path("registre") / "feux-jours.txt"
    if not reg.exists() or not lus.exists():
        raise ErreurSource("FIRMS : registre des feux absent (collecte_feux.py pas encore passée)")
    fin_j = avant or (date.today() - timedelta(days=1))
    fenetre = {(fin_j - timedelta(days=k)).isoformat() for k in range(jours)}
    couverts = set(lus.read_text(encoding="utf-8").split())
    if not fenetre <= couverts:
        raise ErreurSource(f"FIRMS : jours non couverts par le registre ({len(fenetre - couverts)} sur {jours})")
    pts = [{"date": x["jour"], "valeur": float(x["detections"])} for x in csv.DictReader(reg.open(encoding="utf-8"))
           if x["pays"] == code and x["jour"] in fenetre]
    return _releve("NASA FIRMS", f"détections de feux actifs par jour · {code} · VIIRS (registre du bot)",
                   "https://firms.modaps.eosdis.nasa.gov/", pts, avant)


async def wikidata_poste(poste: str, avant: date | None = None) -> dict:
    """Titulaires successifs d'un poste (P39), avec dates de début et de fin : les changements de titulaire."""
    qid = poste if re.fullmatch(r"Q\d+", poste) else None
    if qid is None:
        s = await _get("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": poste,
                                                              "language": "en", "format": "json", "limit": 1})
        if not s.get("search"):
            raise RuntimeError(f"Wikidata : poste introuvable « {poste} »")
        qid = s["search"][0]["id"]
    req = f"""SELECT ?p ?pLabel ?debut ?fin WHERE {{ ?p p:P39 ?st . ?st ps:P39 wd:{qid} ; pq:P580 ?debut .
              OPTIONAL {{ ?st pq:P582 ?fin }} SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}"""
    d = await _get("https://query.wikidata.org/sparql", {"query": req, "format": "json"},
                   {"Accept": "application/sparql-results+json"})
    pts = []
    for b in d.get("results", {}).get("bindings", []):
        fin = _jour((b.get("fin") or {}).get("value"))
        if fin and avant is not None and fin > avant.isoformat():
            fin = None                                    # 0.8.0 (audit M-06) : une fin de mandat future ne se voit pas
        pts.append({"date": _jour(b["debut"]["value"]), "valeur": None,
                    "titre": f"{b['pLabel']['value']} entre en fonction" + (f" (fin : {fin})" if fin else ""),
                    "url": b["p"]["value"]})
    return _releve("Wikidata", f"titulaires du poste {qid} ({poste})", f"https://www.wikidata.org/wiki/{qid}", pts, avant)


# --------------------------------------------------------------------------- textes à une date

def _texte_wiki(w: str) -> str:
    for _ in range(12):                                   # modèles imbriqués (infobox) : du plus intérieur au plus extérieur
        w, n = re.subn(r"\{\{[^{}]*\}\}", "", w)
        if not n:
            break
    w = re.sub(r"\{\|.*?\|\}", "", w, flags=re.S)         # tableaux
    w = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"<[^>]+>|'''?|\[https?://\S+ ([^\]]*)\]", lambda m: m.group(1) or "", w)
    return re.sub(r"\n{3,}", "\n\n", w).strip()


async def wikipedia(titre: str, langue: str = "en", avant: date | None = None) -> dict:
    """L'article tel qu'il était à la date `avant` (dernière révision antérieure), sinon tel qu'il est."""
    p = {"action": "query", "prop": "revisions", "titles": titre, "rvlimit": 1, "rvprop": "timestamp|ids|content",
         "rvslots": "main", "format": "json", "formatversion": 2, "redirects": 1}
    if avant:
        p.update(rvdir="older", rvstart=f"{avant.isoformat()}T23:59:59Z")
    d = await _get(f"https://{langue}.wikipedia.org/w/api.php", p)
    pages = (d.get("query") or {}).get("pages") or []
    revs = pages[0].get("revisions") if pages else None
    if not revs:
        raise RuntimeError(f"Wikipedia : aucune révision de « {titre} » avant {avant}")
    r = revs[0]
    texte = _texte_wiki(((r.get("slots") or {}).get("main") or {}).get("content", ""))
    url = f"https://{langue}.wikipedia.org/w/index.php?oldid={r['revid']}"
    return _releve("Wikipedia", f"{pages[0].get('title', titre)} (révision du {r['timestamp'][:10]})", url,
                   [{"date": r["timestamp"][:10], "valeur": None, "titre": pages[0].get("title", titre), "url": url,
                     "extrait": texte[:6000]}], avant)


async def wayback(url: str, avant: date | None = None) -> dict:
    """La dernière capture de la page ANTÉRIEURE à `avant` (Wayback Machine), en texte."""
    fin = (avant or date.today()).strftime("%Y%m%d") + "235959"
    lignes = await _get("https://web.archive.org/cdx/search/cdx",
                        {"url": url, "to": fin, "output": "json", "limit": -1, "filter": "statuscode:200",
                         "fl": "timestamp,original"})
    if not isinstance(lignes, list) or len(lignes) < 2:
        raise RuntimeError(f"Wayback : aucune capture de {url} avant {fin[:8]}")
    ts, orig = lignes[-1][0], lignes[-1][1]
    page = await _get(f"https://web.archive.org/web/{ts}id_/{orig}", json_=False)
    page = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    texte = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page)).strip()
    j = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
    lien = f"https://web.archive.org/web/{ts}/{orig}"
    return _releve("Wayback Machine (Internet Archive)", f"{orig} (capture du {j})", lien,
                   [{"date": j, "valeur": None, "titre": orig, "url": lien, "extrait": texte[:6000]}], avant)


async def hdx(terme: str, avant: date | None = None) -> dict:
    """Catalogue HDX (OCHA) : jeux de données humanitaires publics, avec leur date de mise à jour."""
    d = await _get("https://data.humdata.org/api/3/action/package_search", {"q": terme, "rows": 10, "sort": "metadata_modified desc"})
    pts = [{"date": _jour(x.get("last_modified") or x.get("metadata_modified")), "valeur": None,
            "titre": f"{x.get('title')} ({(x.get('organization') or {}).get('title', '')})",
            "url": f"https://data.humdata.org/dataset/{x.get('name')}", "extrait": (x.get("notes") or "")[:300]}
           for x in (d.get("result") or {}).get("results", [])]
    return _releve("HDX (OCHA)", f"jeux de données « {terme} »", "https://data.humdata.org/", pts, avant)


# --------------------------------------------------------------------------- 0.10.0 : quatre sources de plus

async def gaza(champ: str = "killed_cum", zone: str = "gaza", avant: date | None = None) -> dict:
    """Tech for Palestine : séries quotidiennes reprises des rapports officiels (Gaza : ministère de la Santé de Gaza ;
    Cisjordanie : OCHA). Valeurs actuelles, sans millésime : un rapport peut être corrigé après coup."""
    fichier = "west_bank_daily.json" if zone == "cisjordanie" else "casualties_daily.json"
    d = await _get(f"https://data.techforpalestine.org/api/v2/{fichier}")
    lignes = d if isinstance(d, list) else []
    pts = []
    for x in lignes:
        if not isinstance(x, dict):
            continue
        j = _jour(x.get("report_date"))
        v = _num(x.get(champ))
        if j and v is not None:
            pts.append({"date": j, "valeur": v})
    primaire = "OCHA (Cisjordanie)" if zone == "cisjordanie" else "ministère de la Santé de Gaza"
    return _releve(f"Tech for Palestine, d'après {primaire}", f"{champ} — {zone}",
                   f"https://data.techforpalestine.org/api/v2/{fichier}", pts, avant, retard=1,
                   revisions="valeurs actuelles, sans millésime : corrections possibles")


async def sanctions_ue(terme: str | None = None, programme: str | None = None, avant: date | None = None) -> dict:
    """Liste consolidée des sanctions financières de l'UE (fichier ouvert de la Commission) : une entrée par personne ou
    entité, datée de sa désignation. La liste ne garde que les désignations EN VIGUEUR : une radiation disparaît,
    d'où un biais de survie en rétrospectif (signalé dans le relevé)."""
    t = await _get("https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content",
                   {"token": "dG9rZW4tMjAxNw"}, json_=False)
    lecteur = csv.DictReader(io.StringIO(t.lstrip("\ufeff")), delimiter=";")
    champs = {k.lower(): k for k in (lecteur.fieldnames or [])}

    def col(*mots: str) -> str | None:
        return next((v for k, v in champs.items() if all(m in k for m in mots)), None)
    c_id, c_nom = col("logical", "id"), col("wholename")
    c_date, c_pub = col("designation", "date"), col("publication", "date")
    c_prog, c_type = col("programme"), col("subjecttype")
    vus: dict[str, dict] = {}
    for r in lecteur:
        ident = (r.get(c_id) if c_id else None) or r.get(c_nom or "", "")
        nom, prog = (r.get(c_nom) or "").strip() if c_nom else "", (r.get(c_prog) or "").strip() if c_prog else ""
        if programme and programme.upper() not in prog.upper():
            continue
        if terme and terme.lower() not in nom.lower() and ident not in vus:
            continue
        # 0.10.1 : la date de désignation manque souvent (sonde : 158 entrées seulement) ; repli sur la date de
        # publication du règlement qui l'inscrit.
        j = (_jour(r.get(c_date)) if c_date else None) or (_jour(r.get(c_pub)) if c_pub else None)
        e = vus.setdefault(ident, {"date": j, "valeur": None, "noms": set(), "programme": prog,
                                   "type": (r.get(c_type) or "") if c_type else ""})
        if j and (not e["date"] or j < e["date"]):
            e["date"] = j
        if nom:
            e["noms"].add(nom)
    pts = [{"date": e["date"], "valeur": None,
            "titre": f"{' / '.join(sorted(e['noms'])[:2])} [{e['programme']}{(' · ' + e['type']) if e['type'] else ''}]"}
           for e in vus.values() if e["date"]]
    return _releve("Commission européenne, liste consolidée des sanctions financières",
                   "désignations en vigueur" + (f" · programme {programme}" if programme else "")
                   + (f" · « {terme} »" if terme else ""),
                   "https://data.europa.eu/data/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions",
                   pts, avant, biais="radiations absentes (liste des désignations en vigueur)")


async def oms(indicateur: str, pays: str, dimension: str | None = None, avant: date | None = None) -> dict:
    """OMS, Global Health Observatory (OData) : indicateurs annuels par pays (ex. WHOSIS_000001, espérance de vie)."""
    filtre = f"SpatialDim eq '{pays}'" + (f" and Dim1 eq '{dimension}'" if dimension else "")
    d = await _get(f"https://ghoapi.azureedge.net/api/{indicateur}", {"$filter": filtre})
    pts = []
    for x in (d.get("value") or []) if isinstance(d, dict) else []:
        v, a = _num(x.get("NumericValue")), x.get("TimeDim")
        if v is None or not a:
            continue
        pts.append({"date": f"{int(a)}-12-31", "valeur": v,
                    "titre": " · ".join(str(x.get(k)) for k in ("Dim1", "Dim2") if x.get(k)) or None})
    # Les estimations de l'OMS paraissent avec un an de retard au moins.
    return _releve("OMS, Global Health Observatory", f"{indicateur} — {pays}" + (f" ({dimension})" if dimension else ""),
                   f"https://www.who.int/data/gho/data/indicators/indicator-details/GHO/{indicateur}", pts, avant,
                   retard=365, revisions="estimations actuelles, révisées d'une édition à l'autre")


async def ecosystemes(registre: str, paquet: str, avant: date | None = None) -> dict:
    """ecosyste.ms : versions publiées d'un paquet open source (registre, ex. npmjs.org, pypi.org, crates.io), datées."""
    from urllib.parse import quote
    base = f"https://packages.ecosyste.ms/api/v1/registries/{quote(registre, safe='')}/packages/{quote(paquet, safe='')}"
    d = await _get(base + "/versions", {"per_page": 1000, "sort": "published_at", "order": "asc"})
    pts = [{"date": _jour(x.get("published_at")), "valeur": None, "titre": f"version {x.get('number')}",
            "publie_le": _jour(x.get("published_at"))}
           for x in (d if isinstance(d, list) else []) if isinstance(x, dict) and _jour(x.get("published_at"))]
    return _releve("ecosyste.ms", f"versions de {paquet} ({registre})", base, pts, avant)


EPOCH_LICENCE = "CC BY 4.0 — Epoch AI (epoch.ai), citer la source"


def _vrai(v) -> bool:
    return str(v or "").strip().lower() not in ("", "0", "false", "no", "non", "none", "nan")


async def epoch_modeles(organisation: str | None = None, domaine: str | None = None, pays: str | None = None,
                        frontiere: bool = False, calcul_min: float | None = None, mesure: str = "sorties",
                        avant: date | None = None) -> dict:
    """0.10.10 : base des modèles d'IA d'Epoch AI (plus de 3 200 notables, 1950 à aujourd'hui), CC BY 4.0. Une ligne par
    modèle, datée de sa publication. `mesure` : « sorties » (événements : compter les sorties) ou « calcul » (calcul
    d'entraînement en FLOP, pour suivre la croissance). Instantané du jour, sans millésime : une ligne peut être ajoutée
    ou corrigée après la date d'information (colonne « Last modified ») ; le relevé compte ces lignes et le signale."""
    t = await _get("https://epoch.ai/data/all_ai_models.csv", json_=False)
    pts, modifiees_apres = [], 0
    for r in csv.DictReader(io.StringIO(t.lstrip("\ufeff"))):
        j = _jour(r.get("Publication date"))
        if not j:
            continue
        if organisation and organisation.lower() not in str(r.get("Organization") or "").lower():
            continue
        if domaine and domaine.lower() not in str(r.get("Domain") or "").lower():
            continue
        if pays and pays.lower() not in str(r.get("Country (of organization)") or "").lower():
            continue
        if frontiere and not _vrai(r.get("Frontier model")):
            continue
        flop = _num(r.get("Training compute (FLOP)"))
        if calcul_min is not None and (flop is None or flop < calcul_min):
            continue
        if mesure == "calcul" and flop is None:
            continue
        if avant and j <= avant.isoformat() and (_jour(r.get("Last modified")) or "") > avant.isoformat():
            modifiees_apres += 1
        pts.append({"date": j, "valeur": flop if mesure == "calcul" else None, "publie_le": j,
                    "titre": f"{r.get('Model')} ({r.get('Organization')})"})
    filtres = " · ".join(x for x in (organisation, domaine, pays, "frontière" if frontiere else None,
                                     f"≥ {calcul_min:g} FLOP" if calcul_min else None) if x)
    return _releve("Epoch AI, base des modèles d'IA", ("calcul d'entraînement (FLOP)" if mesure == "calcul"
                                                       else "sorties de modèles") + (f" — {filtres}" if filtres else ""),
                   "https://epoch.ai/data/ai-models", pts, avant, licence=EPOCH_LICENCE,
                   revisions=f"instantané du jour ; {modifiees_apres} ligne(s) antérieure(s) modifiée(s) après la date "
                             "d'information" if avant else "instantané du jour, sans millésime")


def _colonne(champs: list[str], *mots: str) -> str | None:
    bas = {c.lower(): c for c in champs}
    return next((v for k, v in bas.items() if all(m in k for m in mots)), None)


async def epoch_benchmarks(benchmark: str, modele: str | None = None, avant: date | None = None) -> dict:
    """0.10.10 : résultats de benchmarks d'Epoch AI (archive ZIP de CSV, CC BY 4.0). Une ligne par résultat : date de
    sortie du modèle, score, modèle. Les colonnes sont repérées par leur nom (modèle, score, date), le fichier par le nom
    du benchmark : la sonde vérifie qu'elles existent. Le score d'un modèle peut être mesuré bien après sa sortie : la
    date retenue est celle de la sortie (le relevé le signale)."""
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(await _get_octets("https://epoch.ai/data/benchmark_data.zip")))
    cible = benchmark.lower().replace(" ", "_")
    noms = [n for n in z.namelist() if n.lower().endswith(".csv")]
    fichier = next((n for n in noms if cible in n.lower().replace(" ", "_").replace("-", "_")), None)
    pts = []
    for n in ([fichier] if fichier else noms):
        lecteur = csv.DictReader(io.StringIO(z.read(n).decode("utf-8", "replace").lstrip("\ufeff")))
        ch = lecteur.fieldnames or []
        c_mod = _colonne(ch, "model")
        c_score = _colonne(ch, "best", "score") or _colonne(ch, "score")
        c_date = _colonne(ch, "release", "date") or _colonne(ch, "date")
        c_bench = None if fichier else _colonne(ch, "benchmark")
        if not (c_mod and c_score and c_date) or (not fichier and not c_bench):
            continue
        for r in lecteur:
            if c_bench and cible not in str(r.get(c_bench) or "").lower().replace(" ", "_").replace("-", "_"):
                continue
            if modele and modele.lower() not in str(r.get(c_mod) or "").lower():
                continue
            brut = str(r.get(c_score) or "").strip()
            j, v = _jour(r.get(c_date)), _num(brut.rstrip("%"))
            if v is not None and brut.endswith("%"):
                v /= 100                                    # même échelle que les scores écrits en fraction
            if j and v is not None:
                pts.append({"date": j, "valeur": v, "titre": str(r.get(c_mod))})
    return _releve("Epoch AI, résultats de benchmarks", f"{benchmark}" + (f" — {modele}" if modele else ""),
                   "https://epoch.ai/benchmarks", pts, avant, licence=EPOCH_LICENCE, fichier=fichier,
                   revisions="date = sortie du modèle ; le score peut avoir été mesuré plus tard")


# --------------------------------------------------------------------------- 0.10.27 (d'après ShadowBroker)

R_TERRE_KM = 6371.0088
URL_FRONT_ARCHIVE = "https://codeload.github.com/cyterat/deepstate-map-data/tar.gz/refs/heads/main"
URL_FRONT = "https://raw.githubusercontent.com/cyterat/deepstate-map-data/main/deepstate-map-data.geojson.gz"
_FRONT: dict = {}


async def _geometries_front() -> list[tuple[str, dict]]:
    """(date, géométrie) pour chaque jour. Source sûre : les fichiers quotidiens du dossier data/, datés par leur nom
    (archive du dépôt, un seul téléchargement). Le fichier unifié du même dépôt a des dates vides pour ses 502 premières
    lignes (constat du 2026-11-11) : il ne sert qu'en repli, pour les seuls jours datés. Gardé en mémoire du processus."""
    if "g" in _FRONT:
        return _FRONT["g"]
    import gzip
    import tarfile
    out: list[tuple[str, dict]] = []
    try:
        tf = tarfile.open(fileobj=io.BytesIO(await _get_octets(URL_FRONT_ARCHIVE)), mode="r:gz")
        for m in tf:
            k = re.search(r"/data/deepstatemap_data_(\d{4})(\d{2})(\d{2})\.geojson$", m.name)
            if not k:
                continue
            d = json.load(tf.extractfile(m))
            feats = d.get("features") if d.get("type") == "FeatureCollection" else [d]
            geoms = [f.get("geometry") or f for f in feats or []]
            polys = [c for g in geoms for c in ([g["coordinates"]] if g.get("type") == "Polygon"
                                                 else g.get("coordinates") or [])]
            out.append((f"{k.group(1)}-{k.group(2)}-{k.group(3)}", {"type": "MultiPolygon", "coordinates": polys}))
    except Exception:
        out = []
    if not out:
        d = json.loads(gzip.decompress(await _get_octets(URL_FRONT)).decode("utf-8"))
        out = [(j, f.get("geometry") or {}) for f in d.get("features") or []
               if (j := _jour((f.get("properties") or {}).get("date")))]
    out.sort(key=lambda x: x[0])
    _FRONT["g"] = out
    return out


def _anneaux(geom: dict) -> list[list]:
    g = geom or {}
    if g.get("type") == "Polygon":
        return list(g.get("coordinates") or [])
    if g.get("type") == "MultiPolygon":
        return [r for poly in g.get("coordinates") or [] for r in poly]
    return []


def _surface_km2(geom: dict) -> float:
    """Surface d'un (multi)polygone en lon/lat sur la sphère : somme signée des anneaux (trous comptés en négatif par
    leur orientation, contrôlée ici par la règle : l'anneau extérieur de chaque polygone est positif)."""
    tot = 0.0
    polys = [geom.get("coordinates")] if geom.get("type") == "Polygon" else (geom.get("coordinates") or [])
    for poly in polys:
        for i, r in enumerate(poly or []):
            s = 0.0
            for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
                s += math.radians(x2 - x1) * (2 + math.sin(math.radians(y1)) + math.sin(math.radians(y2)))
            a = abs(s) * R_TERRE_KM ** 2 / 2
            tot += a if i == 0 else -a
    return tot


def _dans(lon: float, lat: float, geom: dict) -> bool:
    """Point dans le (multi)polygone (règle pair-impair sur tous les anneaux : les trous sont exclus)."""
    dedans = False
    for r in _anneaux(geom):
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / ((y2 - y1) or 1e-12) + x1:
                dedans = not dedans
    return dedans


def _distance_bord_km(lon: float, lat: float, geom: dict) -> float:
    """Distance du point au bord le plus proche (projection équirectangulaire locale, précise à l'échelle d'un front)."""
    kx = math.cos(math.radians(lat)) * math.pi / 180 * R_TERRE_KM
    ky = math.pi / 180 * R_TERRE_KM
    best = float("inf")
    for r in _anneaux(geom):
        for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
            ax, ay = (x1 - lon) * kx, (y1 - lat) * ky
            bx, by = (x2 - lon) * kx, (y2 - lat) * ky
            dx, dy = bx - ax, by - ay
            L = dx * dx + dy * dy
            t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
            best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


async def front_ukraine(localite: str | None = None, latitude: float | None = None, longitude: float | None = None,
                        avant: date | None = None) -> dict:
    """Ligne de front en Ukraine, jour par jour depuis le 2024-07-08 : territoire occupé selon DeepState, archivé chaque
    jour par le miroir GitHub cyterat/deepstate-map-data (code GPL-3.0 ; données soumises aux conditions de DeepState :
    seuls des chiffres calculés entrent au registre). Sans coordonnées : surface occupée (km²) par jour. Avec latitude et
    longitude d'une localité : DISTANCE en km de la localité à la zone occupée (0 si elle y est), série de niveaux qui
    se compte avec seuil 0 et sens « <= » (« la localité sera-t-elle occupée ? »). Publication : le lendemain."""
    pts = []
    for j, g in await _geometries_front():
        if not g.get("coordinates"):
            continue
        if latitude is not None and longitude is not None:
            lat, lon = float(latitude), float(longitude)
            v = 0.0 if _dans(lon, lat, g) else round(_distance_bord_km(lon, lat, g), 2)
        else:
            v = round(_surface_km2(g), 1)
        pts.append({"date": j, "valeur": v})
    pts.sort(key=lambda p: p["date"])
    titre = (f"distance (km) de {localite or 'la localité'} ({latitude}, {longitude}) à la zone occupée ; 0 = occupée"
             if latitude is not None and longitude is not None else "surface du territoire ukrainien occupé (km²)")
    return _releve("DeepState, via le miroir cyterat/deepstate-map-data", titre,
                   "https://github.com/cyterat/deepstate-map-data", pts, avant, retard=1,
                   biais="carte d'un projet ukrainien (DeepState) ; aucun autre producteur indépendant")


# 2026-12-13 (demande de l'auteur : « à quoi va servir cette série ? Si elle n'a pas de rôle, il faut lui en trouver
# un ») : les séries branchées sur la carte deviennent lisibles par le bot, bornées à la date d'information.
async def fossiles_russes(groupe: str = "total", avant: date | None = None) -> dict:
    """Paiements quotidiens pour les combustibles fossiles russes, en euros, depuis le 24/02/2022 (Russia Fossil Tracker,
    CREA ; registre/reserve/crea.csv, collecté chaque semaine). Instantané du jour : estimations révisables après coup."""
    import adaptateurs_sources_reserve as asr
    g = str(groupe or "total").strip().lower()
    pts = [{"date": j, "valeur": round(v / 1e6, 2)} for j, v in asr.reserve(Path("registre"), "crea", f"eur_{g}")]
    return _releve("Russia Fossil Tracker (CREA)", f"paiements pour les fossiles russes, {g}, millions d'euros par jour",
                   "https://russiafossiltracker.com/", pts, avant, retard=2,
                   biais="estimations du CREA (flux de navires et prix) ; instantané du jour, sans millésime")


async def acled_pays(pays: str, mesure: str = "violence", avant: date | None = None) -> dict:
    """ACLED agrégé (compte de l'auteur, serveur seulement) : par semaine, événements de violence politique,
    manifestations ou morts, pour un pays ou plusieurs (« A+B », noms anglais d'ACLED). Vide hors du serveur."""
    import adaptateurs_sources_acled as aac
    alias = {"violence": "violence", "events": "violence", "political violence": "violence", "manifestations": "manifestations",
             "demonstrations": "manifestations", "protests": "manifestations", "morts": "morts", "fatalities": "morts",
             "deaths": "morts"}
    m = alias.get(str(mesure or "violence").strip().lower())
    if m is None:
        return _releve("ACLED", f"mesure inconnue : {mesure}", "https://acleddata.com/", [], avant)
    p = ("+".join(pays) if isinstance(pays, (list, tuple)) else str(pays or "")).replace(" ", "_")
    pts = [{"date": j, "valeur": v} for j, v in aac.acled(Path("registre"), p, m)]
    return _releve("ACLED (données agrégées, compte de l'auteur)", f"{m} par semaine, {pays}",
                   "https://acleddata.com/", pts, avant, retard=21,
                   biais="instantané du jour : ACLED corrige ses données après coup ; semaine datée du samedi")


async def conteneurs_singapour(avant: date | None = None) -> dict:
    """Trafic mensuel de conteneurs du port de Singapour, milliers d'EVP, depuis 1995 (MPA, data.gov.sg)."""
    import adaptateurs_sources_reserve as asr
    pts = [{"date": j, "valeur": v} for j, v in asr.reserve(Path("registre"), "conteneurs_sg", "teu_SG")]
    return _releve("MPA Singapour (data.gov.sg)", "trafic de conteneurs du port de Singapour, milliers d'EVP par mois",
                   "https://data.gov.sg/", pts, avant, retard=60)          # mois daté du 1er, publié le mois suivant


async def coupures_internet(pays: str, debut: str = "2022-01-01", avant: date | None = None) -> dict:
    """Alertes de coupure d'Internet par pays (IODA, Georgia Tech ; usage de recherche) : une alerte « critical » est
    un événement daté. Les jours de plusieurs alertes comptent une fois."""
    fin = avant or datetime.now(timezone.utc).date()
    t0 = int(datetime.fromisoformat(f"{_jour(debut) or '2022-01-01'}T00:00:00+00:00").timestamp())
    t1 = int(datetime.fromisoformat(f"{fin.isoformat()}T23:59:59+00:00").timestamp())
    d = await _get("https://api.ioda.inetintel.cc.gatech.edu/v2/outages/alerts",
                   {"entityType": "country", "entityCode": pays.upper()[:2], "from": t0, "until": t1, "limit": 5000})
    lignes = d.get("data") if isinstance(d, dict) else d
    if isinstance(lignes, dict):
        lignes = lignes.get("alerts") or lignes.get("data") or []
    jours: dict[str, set] = {}
    for a in lignes or []:
        if not isinstance(a, dict) or str(a.get("level") or "").lower() != "critical":
            continue
        t = a.get("time") or a.get("from")
        try:
            j = datetime.fromtimestamp(int(t), timezone.utc).date().isoformat()
        except (TypeError, ValueError, OSError):
            j = _jour(t)
        if j:
            jours.setdefault(j, set()).add(str(a.get("datasource") or "?"))
    pts = [{"date": j, "valeur": None, "titre": "alerte critique : " + ", ".join(sorted(s))} for j, s in sorted(jours.items())]
    return _releve("IODA (Georgia Tech)", f"jours d'alerte critique de coupure d'Internet · {pays.upper()[:2]}",
                   f"https://ioda.inetintel.cc.gatech.edu/country/{pays.upper()[:2]}", pts, avant, debut=_jour(debut))


async def lancements(proprietaire: str | None = None, nom: str | None = None, site: str | None = None,
                     avant: date | None = None) -> dict:
    """Lancements spatiaux d'après le catalogue des satellites de CelesTrak (domaine public) : un lancement = un
    indicatif international « AAAA-NNN » ; filtres : propriétaire (code SATCAT : US, PRC, CIS, FR, IND, ESA…), nom
    d'objet (ex. STARLINK) et site de lancement (ex. AFETR, AFWTR, TSC, JSC, BOWIE…)."""
    t = await _get("https://celestrak.org/pub/satcat.csv", json_=False)
    vus: dict[str, dict] = {}
    for r in csv.DictReader(io.StringIO(t.lstrip("\ufeff"))):
        ident = (r.get("OBJECT_ID") or "")[:8]
        j = _jour(r.get("LAUNCH_DATE"))
        if not j or len(ident) < 8:
            continue
        if proprietaire and (r.get("OWNER") or "").upper() != proprietaire.upper():
            continue
        if nom and nom.upper() not in (r.get("OBJECT_NAME") or "").upper():
            continue
        if site and (r.get("LAUNCH_SITE") or "").upper() != site.upper():
            continue
        e = vus.setdefault(ident, {"date": j, "valeur": None, "objets": 0, "site": r.get("LAUNCH_SITE") or ""})
        e["objets"] += 1
    pts = [{"date": e["date"], "valeur": None, "titre": f"{i} · {e['objets']} objet(s) catalogué(s) · site {e['site']}"}
           for i, e in sorted(vus.items(), key=lambda x: x[1]["date"])]
    filtres = " · ".join(x for x in (proprietaire and f"propriétaire {proprietaire}", nom and f"objets « {nom} »",
                                     site and f"site {site}") if x)
    return _releve("CelesTrak, catalogue des satellites (SATCAT)", "lancements" + (f" · {filtres}" if filtres else ""),
                   "https://celestrak.org/satcat/search.php", pts, avant,
                   biais="un lancement sans objet catalogué (échec au décollage) peut manquer")


async def sanctions_us(terme: str | None = None, programme: str | None = None, avant: date | None = None) -> dict:
    """Liste SDN de l'OFAC (sanctions américaines), via OpenSanctions (CC BY-NC 4.0, usage non commercial) : une cible
    par ligne, datée de sa première apparition dans les relevés d'OpenSanctions. Les cibles déjà présentes au premier
    relevé (stock initial, toutes à la même date) sont retirées : leur date ne dit pas quand elles ont été désignées."""
    t = await _get("https://data.opensanctions.org/datasets/latest/us_ofac_sdn/targets.simple.csv", json_=False)
    lignes = list(csv.DictReader(io.StringIO(t.lstrip("\ufeff"))))
    dates = [_jour(r.get("first_seen")) for r in lignes]
    stock = min((x for x in dates if x), default=None)
    pts = []
    for r, j in zip(lignes, dates):
        if not j or j == stock:
            continue
        if programme and programme.upper() not in (r.get("sanctions") or "").upper():
            continue
        if terme and terme.lower() not in ((r.get("name") or "") + " " + (r.get("aliases") or "")).lower():
            continue
        pts.append({"date": j, "valeur": None,
                    "titre": f"{(r.get('name') or '')[:80]} [{(r.get('schema') or '')}] {(r.get('countries') or '')[:30]}"})
    pts.sort(key=lambda p: p["date"])
    return _releve("OFAC, liste SDN, via OpenSanctions", "nouvelles cibles des sanctions américaines"
                   + (f" · programme {programme}" if programme else "") + (f" · « {terme} »" if terme else ""),
                   "https://www.opensanctions.org/datasets/us_ofac_sdn/", pts, avant,
                   biais=f"dates = première apparition chez OpenSanctions ; stock initial du {stock} retiré ; radiations absentes")


# --------------------------------------------------------------------------- catalogue


# --------------------------------------------------------------------------- 0.10.40 : DBnomics

DBNOMICS = "https://api.db.nomics.world/v22"
RETARD_DBNOMICS = {"annual": 450, "quarterly": 75, "monthly": 45, "weekly": 10, "daily": 2}


def _periode_dbnomics(periode: str, debut_jour: str | None) -> str | None:
    """« 2024 », « 2024-03 », « 2024-Q1 », « 2024-S1 », « 2024-W05 », « 2024-03-15 » → jour ISO. DBnomics donne aussi
    `period_start_day` : la date de DÉBUT de période ; on garde la convention du module (date de la période)."""
    return _jour(debut_jour) if debut_jour else _jour(periode)


def parser_dbnomics(d: dict) -> tuple[dict, list[dict]]:
    docs = ((d.get("series") or {}).get("docs") or [])
    if not docs:
        raise RuntimeError("DBnomics : série introuvable (vérifier fournisseur/jeu/code, ex. IMF/WEO:latest/FRA.NGDP_RPCH)")
    x = docs[0]
    freq = str(x.get("@frequency") or "").lower()
    retard = RETARD_DBNOMICS.get(freq, 60)
    pts = []
    debuts = x.get("period_start_day") or [None] * len(x.get("period") or [])
    for per, deb, v in zip(x.get("period") or [], debuts, x.get("value") or []):
        j, val = _periode_dbnomics(str(per), deb), _num(v)
        # les jeux du FMI (WEO) contiennent des PROJECTIONS : jamais une période postérieure à aujourd'hui
        if j and val is not None and j <= date.today().isoformat():
            pts.append({"date": j, "valeur": val, "publie_le": (date.fromisoformat(j) + timedelta(days=retard)).isoformat()})
    return x, pts


async def dbnomics(serie: str, avant: date | None = None) -> dict:
    """DBnomics (Banque de France, Cepremap) : une seule API, sans clé, pour les séries de près de 80 fournisseurs
    (FMI, OCDE, BCE, Eurostat, BIS, OIT, instituts nationaux). `serie` = « fournisseur/jeu/code ». Valeurs actuelles,
    sans millésime : révisions possibles (pour l'économie américaine en rétrospectif, préférer ALFRED)."""
    serie = serie.strip().strip("/")
    d = await _get(f"{DBNOMICS}/series/{serie}", {"observations": 1, "format": "json"})
    x, pts = parser_dbnomics(d)
    titre = f"{x.get('provider_code', '')}/{x.get('dataset_code', '')}/{x.get('series_code', '')} · {x.get('series_name', '')}"
    return _releve("DBnomics", titre, f"https://db.nomics.world/{serie}", pts, avant,
                   frequence=x.get("@frequency"), revisions="valeurs actuelles, sans millésime : révisions possibles")


async def dbnomics_recherche(terme: str, avant: date | None = None) -> dict:
    """Trouver l'identifiant d'une série DBnomics : les séries dont le nom contient les mots-clés (en anglais)."""
    d = await _get(f"{DBNOMICS}/search", {"q": terme, "limit": 10})
    pts = []
    for x in ((d.get("results") or {}).get("docs") or []):
        code = f"{x.get('provider_code')}/{x.get('code')}"
        pts.append({"date": _jour(x.get("indexed_at") or x.get("converted_at")), "valeur": None,
                    "titre": f"jeu {code} — {x.get('name', '')} ({x.get('nb_series', '?')} séries)",
                    "url": f"https://db.nomics.world/{code}", "extrait": (x.get("description") or "")[:300]})
    return _releve("DBnomics (recherche)", f"jeux de données « {terme} »", "https://db.nomics.world/", pts, None)


# 0.10.149 (décision d'auteur du 2026-11-15, 20 h 57 : « on le met pour Metaculus ») : GeoConfirmed, bénévoles qui
# géolocalisent les images de guerre publiées en ligne (Ukraine depuis le 24 février 2022, et d'autres conflits).
# Export KML public par conflit (même adresse que la bibliothèque libre osint-geo-extractor, avec l'accord de
# l'auteur). Chaque point : une image vérifiée et localisée, datée. Utile pour les questions sur un front (prise d'une
# ville, avancée) : où sont les combats, à quelle distance, à quel rythme. Licence non affichée : usage de lecture.
MOIS_EN = {m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}


def _date_geoconfirmed(*textes: str) -> str | None:
    import re as _re
    for t in textes:
        if not t:
            continue
        m = _re.search(r"(20\d\d)-(\d\d)-(\d\d)", t)
        if m:
            return m.group(0)
        m = _re.search(r"\b(\d{1,2})\s*(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*\.?\s*(20\d\d)\b", t.upper())
        if m:
            return f"{m.group(3)}-{MOIS_EN[m.group(2)]:02d}-{int(m.group(1)):02d}"
    return None


def lire_kml_geoconfirmed(kml: str) -> list[dict]:
    import re as _re
    import xml.etree.ElementTree as ET
    racine = ET.fromstring(kml.encode("utf-8") if isinstance(kml, str) else kml)
    ns = lambda tag: tag.split("}", 1)[-1]
    out = []
    for pm in racine.iter():
        if ns(pm.tag) != "Placemark":
            continue
        champs, coords = {}, None
        for e in pm.iter():
            t = ns(e.tag)
            if t in ("name", "description", "when", "begin") and e.text:
                champs.setdefault(t, e.text.strip())
            elif t == "Data" and e.get("name"):
                v = "".join(e.itertext()).strip()
                champs.setdefault("data_" + e.get("name").lower(), v)
            elif t == "coordinates" and e.text and coords is None:
                parts = e.text.strip().split()[0].split(",")
                try:
                    coords = (float(parts[1]), float(parts[0]))
                except (ValueError, IndexError):
                    coords = None
        d = _date_geoconfirmed(champs.get("when", ""), champs.get("begin", ""),
                               *[v for k, v in champs.items() if k.startswith("data_") and "date" in k],
                               champs.get("name", ""), _re.sub(r"<[^>]+>", " ", champs.get("description", "")))
        if d and coords:
            out.append({"date": d, "lat": coords[0], "lon": coords[1], "titre": champs.get("name", "")[:200]})
    return out


async def geoconfirmed(conflit: str = "Ukraine", latitude: float | None = None, longitude: float | None = None,
                       rayon_km: float | None = None, jours: int = 90, avant: date | None = None) -> dict:
    import io as _io
    import math as _math
    import zipfile as _zip
    brut = await _get_octets(f"https://geoconfirmed.org/api/map/ExportAsKml/{conflit}")
    try:
        z = _zip.ZipFile(_io.BytesIO(brut))
        nom = next((n for n in z.namelist() if n.lower().endswith(".kml")), None)
        kml = z.read(nom).decode("utf-8") if nom else ""
    except _zip.BadZipFile:
        kml = brut.decode("utf-8", errors="replace")
    evts = lire_kml_geoconfirmed(kml)
    fin = avant or date.today()
    debut = (fin - timedelta(days=jours)).isoformat()
    pts = []
    for e in evts:
        if not (debut <= e["date"] < fin.isoformat()):
            continue
        dist = None
        if latitude is not None and longitude is not None:
            la1, lo1, la2, lo2 = map(_math.radians, (float(latitude), float(longitude), e["lat"], e["lon"]))
            dist = 6371 * 2 * _math.asin(_math.sqrt(_math.sin((la2 - la1) / 2) ** 2
                                                    + _math.cos(la1) * _math.cos(la2) * _math.sin((lo2 - lo1) / 2) ** 2))
            if rayon_km and dist > float(rayon_km):
                continue
        pts.append({"date": e["date"], "valeur": round(dist, 1) if dist is not None else None,
                    "titre": e["titre"], "url": "https://geoconfirmed.org/"})
    pts.sort(key=lambda x: x["date"])
    zone = f" à moins de {rayon_km} km de ({latitude}, {longitude})" if rayon_km else ""
    return _releve("GeoConfirmed", f"images de guerre géolocalisées · {conflit}{zone} · valeur = distance en km au point donné",
                   f"https://geoconfirmed.org/", pts, avant, debut, evenements_lus=len(evts))

CATALOGUE: dict[str, dict] = {
    "fred": {"fn": fred, "nature": "niveau", "cle": "FRED_API_KEY", "comptable": True,
             "params": '{"serie": "identifiant FRED, ex. UNRATE, CPIAUCSL, DGS10, FEDFUNDS", "debut": "AAAA-MM-JJ facultatif"}',
             "pour": "séries économiques et financières américaines (taux, chômage, prix, dette, marchés)"},
    "gdpnow": {"fn": gdpnow, "nature": "niveau", "cle": "FRED_API_KEY", "comptable": True,
               "params": '{"serie": "GDPNOW (PIB) ou une composante, ex. PCENOW", "debut": "AAAA-MM-JJ facultatif"}',
               "pour": "nowcast de la croissance du PIB américain du trimestre en cours (GDPNow, Fed d'Atlanta), tel "
                       "qu'il était publié à la date de la question ; une donnée d'entrée, pas une probabilité"},
    "nowcast_inflation": {"fn": nowcast_inflation, "nature": "niveau", "comptable": True,
                          "params": '{"mesure": "CPI, Core CPI, PCE ou Core PCE", "genre": "variation_mensuelle, '
                                    'glissement_annuel ou trimestre_annualise"}',
                          "pour": "nowcast de l'inflation américaine du mois et du trimestre en cours (Fed de Cleveland), "
                                  "relevés quotidiens du bot ; une donnée d'entrée, pas une probabilité"},
    "banque_mondiale": {"fn": banque_mondiale, "nature": "niveau", "comptable": True,
                        "params": '{"pays": "ISO3 ou WLD", "indicateur": "code, ex. NY.GDP.MKTP.KD.ZG"}',
                        "pour": "indicateurs annuels par pays (PIB, inflation, population, dette)"},
    "bce": {"fn": bce, "nature": "niveau", "comptable": True, "params": '{"cle": "flux/clé SDMX, ex. EXR/D.USD.EUR.SP00.A"}',
            "pour": "taux de change, taux directeurs et monnaie de la zone euro"},
    "eurostat": {"fn": eurostat, "nature": "niveau", "comptable": True,
                 "params": '{"jeu": "code, ex. une_rt_m", "filtres": {"geo": "FR", "...": "une valeur par dimension"}}',
                 "pour": "statistiques européennes (chômage, inflation HICP, PIB) par pays ; réfugiés en Europe, mensuel : "
                         "migr_asytpsm (bénéficiaires de la protection temporaire en fin de mois, filtres geo, "
                         "citizen, sex=T, age=TOTAL, unit=PER, freq=M) et migr_asyappctzm (demandes d'asile, mêmes "
                         "filtres plus applicant=FRST pour les premières demandes ou TOTAL) ; codes pays à 2 lettres "
                         "(UA, SY, AF, DE ; EU27_2020 pour l'UE ; EL pour la Grèce, UK pour le Royaume-Uni) ; "
                         "valeurs actuelles, révisables"},
    "tresor": {"fn": tresor, "nature": "niveau", "comptable": True,
               "params": '{"jeu": "ex. v2/accounting/od/avg_interest_rates", "champ": "ex. avg_interest_rate_amt", '
                         '"filtre": "facultatif, ex. security_desc:eq:Total Marketable"}',
               "pour": "finances fédérales américaines (dette, taux moyens, dépenses)"},
    "bls": {"fn": bls, "nature": "niveau", "comptable": True, "params": '{"serie": "identifiant BLS, ex. CUUR0000SA0, LNS14000000"}',
            "pour": "emploi et prix américains"},
    "census_eits": {"fn": census_eits, "nature": "niveau", "comptable": True,
                    "params": '{"programme": "marts|resconst|ressales|vip|advm3|mtis|ftd", "categorie": "code de catégorie, ex. 44X72 (ventes au détail totales)", "type_donnee": "code de type, ex. SM (ventes mensuelles)", "ajuste": "yes|no"}',
                    "pour": "indicateurs économiques mensuels américains du Census Bureau : ventes au détail, logement, construction, biens durables, stocks, commerce extérieur"},
    "unhcr": {"fn": unhcr, "nature": "niveau", "comptable": True,
              "params": '{"pays_origine": "ISO3 facultatif", "pays_asile": "ISO3 facultatif", "champ": "refugees|asylum_seekers|idps"}',
              "pour": "réfugiés et déplacés par année"},
    "fts": {"fn": fts, "nature": "flux", "comptable": True, "params": '{"pays": "ISO3", "annees": [2021, 2022, "..."]}',
            "pour": "financement humanitaire reçu par année"},
    "ucdp": {"fn": ucdp, "nature": "flux", "cle": "UCDP_TOKEN", "comptable": True,
             "params": '{"pays": "nom anglais ou code Gleditsch-Ward (ex. Sudan ou 625), facultatif", "debut": "AAAA-MM-JJ"}',
             "pour": "événements de violence organisée et morts estimés (à agréger par mois ou par an)"},
    "geoconfirmed": {"fn": geoconfirmed, "nature": "evenements", "comptable": True,
                     "params": '{"conflit": "Ukraine (défaut) ou autre carte GeoConfirmed", "latitude": "facultatif", "longitude": "facultatif", "rayon_km": "facultatif, ex. 20", "jours": 90}',
                     "pour": "combats et frappes vérifiés par géolocalisation d'images (front ukrainien surtout) : où, quand, à quelle distance d'une ville ; complète front_ukraine (DeepState) par un producteur indépendant"},
    "usgs_seismes": {"fn": usgs_seismes, "nature": "evenements", "comptable": True,
                     "params": '{"magnitude_min": 6.0, "debut": "AAAA-MM-JJ", "latitude": "…", "longitude": "…", "rayon_km": "…"}',
                     "pour": "séismes (dates et magnitudes)"},
    "gdacs": {"fn": gdacs, "nature": "evenements", "comptable": True,
              "params": '{"types": "EQ;TC;FL;VO;DR;WF;TS", "debut": "AAAA-MM-JJ", "alerte": "Orange;Red"}',
              "pour": "alertes de catastrophes (séismes, cyclones, inondations, volcans, sécheresses, feux, tsunamis)"},
    "eonet": {"fn": eonet, "nature": "evenements", "comptable": True,
              "params": '{"categorie": "wildfires|severeStorms|volcanoes|floods|… facultatif", "jours": 60}',
              "pour": "événements naturels en cours (état présent)"},
    "federal_register": {"fn": federal_register, "nature": "evenements", "comptable": True,
                         "params": '{"terme": "mots-clés", "type_doc": "PRESDOCU|RULE|PRORULE|NOTICE facultatif"}',
                         "pour": "décrets, règles et documents présidentiels américains"},
    "firms": {"fn": firms, "nature": "flux", "cle": "FIRMS_MAP_KEY", "comptable": True,
              "params": '{"pays": "ISO3 ou ISO2", "jours": "1 à 10"}', "pour": "feux actifs détectés par satellite (10 derniers jours)"},
    "wikidata_poste": {"fn": wikidata_poste, "nature": "evenements", "comptable": True,
                       "params": '{"poste": "intitulé en anglais ou QID, ex. President of France"}',
                       "pour": "titulaires successifs d'un poste (durées en fonction, changements)"},
    "wikipedia": {"fn": wikipedia, "nature": "texte", "comptable": False, "params": '{"titre": "titre exact de l\'article", "langue": "en"}',
                  "pour": "l'article tel qu'il était à la date d'information"},
    "wayback": {"fn": wayback, "nature": "texte", "comptable": False, "params": '{"url": "adresse exacte d\'une page"}',
                "pour": "une page officielle telle qu'elle était à la date d'information"},
    "hdx": {"fn": hdx, "nature": "texte", "comptable": False, "params": '{"terme": "mots-clés"}', "pour": "jeux de données humanitaires (HDX)"},
    "gaza": {"fn": gaza, "nature": "niveau", "comptable": True,
             "params": '{"champ": "killed_cum|injured_cum|killed|killed_children_cum|…", "zone": "gaza|cisjordanie"}',
             "pour": "victimes à Gaza et en Cisjordanie, séries quotidiennes (cumuls et quotidiens)"},
    "sanctions_ue": {"fn": sanctions_ue, "nature": "evenements", "comptable": True,
                     "params": '{"terme": "nom facultatif", "programme": "code facultatif, ex. RUS, IRN, BLR"}',
                     "pour": "désignations aux sanctions financières de l'UE (qui, quand, quel programme)"},
    "oms": {"fn": oms, "nature": "niveau", "comptable": True,
            "params": '{"indicateur": "code GHO, ex. WHOSIS_000001", "pays": "ISO3", "dimension": "facultatif, ex. SEX_BTSX"}',
            "pour": "indicateurs de santé annuels par pays (OMS)"},
    "ecosystemes": {"fn": ecosystemes, "nature": "evenements", "comptable": True,
                    "params": '{"registre": "npmjs.org|pypi.org|crates.io|…", "paquet": "nom exact"}',
                    "pour": "versions publiées d'un logiciel open source (dates de sortie)"},
    "fossiles_russes": {"fn": fossiles_russes, "nature": "flux", "comptable": True,
                        "params": '{"groupe": "total | oil | gas | coal"}',
                        "pour": "recettes de la Russie tirées des combustibles fossiles, euros par jour depuis février 2022 "
                                "(CREA) : sanctions, plafond de prix, économie de guerre russe"},
    "acled_pays": {"fn": acled_pays, "nature": "flux", "comptable": True,
                   "fichier": str(Path.home() / "donnees" / "acled" / "series.csv"),
                   "params": '{"pays": "nom anglais d\'ACLED, ex. Sudan, Democratic Republic of Congo ; plusieurs : A+B", '
                             '"mesure": "violence | manifestations | morts"}',
                   "pour": "conflits et manifestations par pays et par semaine depuis 1997 (ACLED) : questions sur un nombre "
                           "d'événements ou de morts, une escalade, des protestations"},
    "conteneurs_singapour": {"fn": conteneurs_singapour, "nature": "flux", "comptable": True, "params": "{}",
                             "pour": "trafic mensuel de conteneurs du port de Singapour depuis 1995 (commerce mondial, "
                                     "détroits, chaînes d'approvisionnement)"},
    "epoch_modeles": {"fn": epoch_modeles, "nature": "evenements", "comptable": True,
                      "params": '{"organisation": "facultatif, ex. OpenAI", "domaine": "facultatif, ex. Language", '
                                '"pays": "facultatif", "frontiere": true, "calcul_min": 1e25, "mesure": "sorties|calcul"}',
                      "pour": "sorties de modèles d'IA et calcul d'entraînement (Epoch AI, CC BY 4.0)"},
    "front_ukraine": {"fn": front_ukraine, "nature": "niveau", "comptable": True,
                      "params": '{"localite": "nom facultatif", "latitude": "facultatif, ex. 48.28", "longitude": "facultatif, ex. 37.18"}',
                      "pour": "ligne de front en Ukraine, quotidienne depuis 2024-07 : surface occupée (km²), ou, avec les "
                              "coordonnées d'une localité, sa distance (km) à la zone occupée (seuil 0, sens « <= » : "
                              "la localité sera-t-elle prise ?)"},
    "coupures_internet": {"fn": coupures_internet, "nature": "evenements", "comptable": True,
                          "params": '{"pays": "code ISO2, ex. IR", "debut": "AAAA-MM-JJ"}',
                          "pour": "jours d'alerte critique de coupure d'Internet dans un pays (IODA)"},
    "lancements": {"fn": lancements, "nature": "evenements", "comptable": True,
                   "params": '{"proprietaire": "code SATCAT facultatif, ex. US, PRC, CIS, IND", "nom": "facultatif, ex. STARLINK", '
                             '"site": "facultatif, ex. AFETR"}',
                   "pour": "lancements spatiaux datés (CelesTrak, domaine public)"},
    "sanctions_us": {"fn": sanctions_us, "nature": "evenements", "comptable": True,
                     "params": '{"terme": "nom facultatif", "programme": "facultatif, ex. RUSSIA-EO14024, IRAN, SDGT"}',
                     "pour": "nouvelles cibles des sanctions américaines (OFAC, via OpenSanctions)"},
    "cours_officiel": {"fn": cours_officiel, "nature": "niveau", "comptable": True,
                       "params": '{"banque": "cbr (Banque de Russie, roubles) ou nbu (Banque nationale d\'Ukraine, hryvnias)", '
                                 '"devise": "USD, EUR, CNY…", "debut": "AAAA-MM-JJ"}',
                       "pour": "cours officiel quotidien du rouble ou de la hryvnia (banques centrales, absents de DBnomics)"},
    "dbnomics": {"fn": dbnomics, "nature": "niveau", "comptable": True,
                 "params": '{"serie": "fournisseur/jeu/code, ex. IMF/WEO:latest/FRA.NGDP_RPCH, OECD/MEI/FRA.LRHUTTTT.STSA.M"}',
                 "pour": "séries de près de 80 fournisseurs en une API (FMI, OCDE, BCE, Eurostat, BIS, OIT, instituts nationaux), "
                         "dont BOE (Bank of England : taux directeur, monnaie), ONS (Royaume-Uni : prix, emploi, PIB), "
                         "ROSSTAT (Russie), MOSPI (Inde), NBS (Chine), BOJ et STATJP (Japon), TCMB (Turquie), BCB (Brésil), "
                         "SARB (Afrique du Sud), INEGI (Mexique), INDEC (Argentine), EIA (énergie américaine) ; "
                         "pour les autres séries américaines, préférer fred ou bls ; "
                         "trouver le code avec dbnomics_recherche"},   # fournisseurs nommés le 2026-11-30 (relu « prêt »)
    "dbnomics_recherche": {"fn": dbnomics_recherche, "nature": "texte", "comptable": False,
                           "params": '{"terme": "mots-clés en anglais, ex. unemployment France"}',
                           "pour": "trouver le jeu DBnomics qui contient une série (avant d'appeler dbnomics)"},
    "epoch_benchmarks": {"fn": epoch_benchmarks, "nature": "niveau", "comptable": True,
                         "params": '{"benchmark": "nom, ex. GPQA Diamond, FrontierMath, SWE-bench", "modele": "facultatif"}',
                         "pour": "scores des modèles d'IA aux benchmarks, datés de la sortie du modèle (Epoch AI, CC BY 4.0)"},
}


# 2026-11-30 : sources exotiques (sonde run 46419489274) ; montrées au chercheur après relecture indépendante
EXOTIQUES_ACTIFS = True    # relecture indépendante « prêt » après corrections (2026-11-30)
EPSS_ACTIF = False         # EPSS est une probabilité de modèle (FIRST) : en attente de la décision de l'auteur
CATALOGUE_EXOTIQUES = {
    "rancongiciels": {"fn": rancongiciels, "nature": "evenements", "comptable": True,
                      "params": '{"pays": "code ISO2 facultatif, ex. US", "groupe": "nom facultatif, ex. akira, qilin"}',
                      "pour": "victimes revendiquées par les groupes de rançongiciels, datées (ransomware.live)"},
    "epss": {"fn": epss, "nature": "niveau", "comptable": True,
             "params": '{"cve": "identifiant, ex. CVE-2024-3400"}',
             "pour": "probabilité qu'une faille informatique soit exploitée dans les 30 jours, avec historique (FIRST EPSS)"},
    "meteo_spatiale": {"fn": meteo_spatiale, "nature": "niveau", "comptable": True,
                       "params": '{"mesure": "kp (indice géomagnétique observé, 7 jours) ou alertes (alertes émises)"}',
                       "pour": "tempêtes géomagnétiques et météo spatiale observées (NOAA SWPC, hors prévisions)"},
    "fec": {"fn": fec, "nature": "niveau", "comptable": True,
            "params": '{"candidat": "nom, ex. Newsom"}',
            "pour": "fonds levés, dépensés et trésorerie d'un candidat américain par cycle (FEC, déclarations officielles)"},
    "alertes_israel": {"fn": alertes_israel, "nature": "flux", "comptable": True,
                       "params": "{}",
                       "pour": "nombre d'alertes de défense passive (roquettes, drones…) par jour en Israël, historique récent"},
    "maladies_animales_angleterre": {"fn": maladies_animales_angleterre, "nature": "evenements", "comptable": True,
                                     "params": '{"maladie": "bird-flu (défaut), bluetongue, african-swine-fever, '
                                               'foot-and-mouth-disease, newcastle-disease…"}',
                                     "pour": "cas confirmés de maladies animales réglementées en Angleterre (grippe "
                                             "aviaire dans les élevages et chez les oiseaux captifs, fièvre catarrhale…), "
                                             "datés, avec référence de cas (APHA/Défra, gov.uk) : questions sur un "
                                             "nombre de foyers dans une saison"},
    "missiles_ukraine": {"fn": missiles_ukraine, "nature": "flux", "comptable": True,
                         "params": '{"famille": "total (défaut), bilan_national (chiffre du bilan du matin, cité par les dépêches), '
                                   'drones (attaque et leurres), missiles ou reconnaissance", '
                                   '"mesure": "lances (défaut) ou abattus"}',
                         "pour": "missiles et drones lancés contre l'Ukraine et abattus, par jour depuis 2022 (bilans de "
                                 "l'armée de l'air ukrainienne) : questions sur un nombre d'attaques, de drones ou de "
                                 "missiles, un taux d'interception ; le total peut recouper le bilan national (lignes régionales)"},
    "alertes_sante_uk": {"fn": alertes_sante_uk, "nature": "niveau", "comptable": False,
                         "params": '{"type_alerte": "cold (défaut) ou heat"}',
                         "pour": "alertes santé-météo de l'UKHSA (froid ou chaleur) par région d'Angleterre en ce "
                                 "moment : vert, jaune, orange, rouge (état présent seulement, aucun historique)"},
    "alertes_ukraine": {"fn": alertes_ukraine, "nature": "evenements", "comptable": False,
                        "params": "{}",
                        "pour": "régions d'Ukraine sous alerte aérienne en ce moment (état courant, sans historique)"},
}
if EXOTIQUES_ACTIFS:
    CATALOGUE.update({k: v for k, v in CATALOGUE_EXOTIQUES.items() if k != "epss" or EPSS_ACTIF})


def catalogue_texte(env=os.environ) -> str:
    lignes = []
    for nom, c in CATALOGUE.items():
        if c.get("cle") and not env.get(c["cle"]):
            continue                                        # sans sa clé, la source n'est pas proposée
        if c.get("fichier") and not Path(c["fichier"]).exists():
            continue                                        # données gardées sur le serveur : absentes ailleurs
        lignes.append(f"- {nom}{' (comptable)' if c['comptable'] else ''} : {c['pour']}. Paramètres : {c['params']}")
    return "\n".join(lignes)


async def appeler(source: str, params: dict, avant: date | None) -> dict:
    c = CATALOGUE.get(source)
    if c is None:
        raise RuntimeError(f"source inconnue : {source}")
    import inspect
    admis = set(inspect.signature(c["fn"]).parameters) - {"avant"}
    return await c["fn"](**{k: v for k, v in (params or {}).items() if k in admis}, avant=avant)


def texte_releve(r: dict, n: int = 40) -> str:
    """Le relevé en clair pour le modèle : les n derniers points, datés et sourcés."""
    pts = r.get("points") or []
    tete = f"{r['source']} — {r['titre']} — {r['url']} ({len(pts)} points" + (
        f", du {pts[0]['date']} au {pts[-1]['date']}" if pts else "") + (
        f" ; borné au {r['date_limite']}" if r.get("date_limite") else "") + (
        f" ; millésime {r['millesime']}" if r.get("millesime") else "") + ")"
    corps = []
    for p in pts[-n:]:
        bits = [f"[{p['date']}]"]
        if p.get("valeur") is not None:
            bits.append(f"{p['valeur']:g}")
        if p.get("titre"):
            bits.append(str(p["titre"]))
        if p.get("url") and p.get("url") != r["url"]:
            bits.append(f"— {p['url']}")
        corps.append(" ".join(bits) + (f"\n{p['extrait']}" if p.get("extrait") else ""))
    return tete + "\n" + "\n".join(corps)


# --------------------------------------------------------------------------- le compte (bras B)

from alphabet_compte import _agreger, _remplit, compter  # noqa: E402,F401  (0.9.5)


Llm = Callable[[str], Awaitable[str]]
