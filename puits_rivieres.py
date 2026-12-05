"""Puits « rivières » : débits et hauteurs d'eau des agences officielles, à la demande (2026-12-05).

Décision de l'auteur du 2026-12-05, 11 h 25 (« ça coûte rien, donc on le fait ») après lecture de RivRetrieve
(https://github.com/RivRetrieve/RivRetrieve, MIT) : aucune collecte de stations à l'avance ; quand une question parle
d'un cours d'eau, le bot va chercher la station la plus proche du lieu sur ce cours d'eau, auprès de l'agence du pays,
et lit sa série au jour le jour, bornée à la date d'information (`avant`). RivRetrieve a servi de guide (agences,
points d'accès) ; aucun code n'en est repris.

Agences (toutes ouvertes, sans clé) :
- États-Unis : USGS Water Data OGC API (moyennes journalières, décennies d'historique) ;
- Allemagne : PEGELONLINE (WSV) — hauteurs d'eau seulement, 31 derniers jours au plus (historique non publié) ;
- France : Hub'Eau hydrométrie (moyennes journalières de débit, maximums journaliers de hauteur) ;
- Royaume-Uni : Environment Agency, Hydrology API (moyennes journalières) ;
- Canada : ECCC, API GeoMet-OGC (archives HYDAT, puis 30 jours en temps réel).

Paramètres : pays (code ISO2), cours_d_eau (nom), lieu (ville ou station), latitude / longitude du lieu (facultatives
mais conseillées), mesure (« debit » ou « hauteur »), debut (AAAA-MM-JJ). Le relevé dit quelle station a été retenue,
à quelle distance du lieu, et dans quelle unité.
"""
from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

import alphabet_puits as ap

RAYON_KM = 60.0
PAYS = ("US", "DE", "FR", "GB", "CA")


class StationIntrouvable(ap.ErreurSource):
    """Aucune station du cours d'eau près du lieu."""


def _plat(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _mots_riviere(nom: str) -> list[str]:
    """Mots distinctifs d'un nom de cours d'eau (« la Seine » → [seine], « Mississippi River » → [mississippi])."""
    vides = {"la", "le", "les", "l", "river", "riviere", "fleuve", "fluss", "rio", "the", "de", "du", "des", "r"}
    return [m for m in _plat(nom).split() if m not in vides and len(m) > 1]


def _distance_km(a, b, c, d) -> float:
    if None in (a, b, c, d):
        return float("nan")
    p1, p2, dl = math.radians(a), math.radians(c), math.radians(d - b)
    x = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(x)))


def choisir(stations: list[dict], cours_d_eau: str, lieu: str | None, lat: float | None, lon: float | None) -> dict:
    return candidats(stations, cours_d_eau, lieu, lat, lon)[0]


def candidats(stations: list[dict], cours_d_eau: str, lieu: str | None, lat: float | None, lon: float | None) -> list[dict]:
    """Stations {id, nom, riviere, lat, lon} du cours d'eau, la plus pertinente d'abord (la plus proche du lieu, ou dont
    le nom contient le lieu, faute de coordonnées). Lève StationIntrouvable."""
    mots = _mots_riviere(cours_d_eau)
    sur = [s for s in stations if mots and all(m in _plat(f"{s.get('riviere', '')} {s.get('nom', '')}") for m in mots)]
    if not sur:
        raise StationIntrouvable(f"aucune station sur « {cours_d_eau} »")
    for s in sur:
        s["distance_km"] = _distance_km(lat, lon, s.get("lat"), s.get("lon"))
    lieu_p = _plat(lieu or "")
    if lat is not None and lon is not None:
        proches = [s for s in sur if s["distance_km"] == s["distance_km"] and s["distance_km"] <= RAYON_KM]
        if proches:
            # à distance égale à 5 km près, préférer la station dont le nom contient le lieu
            return sorted(proches, key=lambda s: (round(s["distance_km"] / 5), lieu_p not in _plat(s.get("nom", "")),
                                                  s["distance_km"]))
    if lieu_p:
        nommees = [s for s in sur if lieu_p and lieu_p in _plat(s.get("nom", ""))]
        if nommees:
            return nommees
    raise StationIntrouvable(f"aucune station sur « {cours_d_eau} » à moins de {RAYON_KM:.0f} km de « {lieu} »")


ESSAIS = 4
RECENT = 75


async def meilleure(cands: list[dict], lire, fin: str):
    """Sonde du 2026-12-05 : la station la plus proche n'a pas toujours de série (Memphis : un point kilométrique sans
    données ; Paris : station de secours arrêtée en mars). On lit jusqu'à ESSAIS stations, dans l'ordre, et on garde
    la PLUS PROCHE dont la série est récente (moins de RECENT jours avant la fin) ; sinon celle dont la série va le plus
    loin (seconde sonde : Kingston, série validée à 56 jours, remplacée à tort par Windsor à 21 km)."""
    garde, erreurs = None, []
    for s in cands[:ESSAIS]:
        try:
            pts, unite, url = await lire(s)
        except ap.ErreurSource as e:
            erreurs.append(str(e)[:120])
            continue
        pts = [p for p in pts if p.get("date") and p.get("valeur") is not None]
        if not pts:
            continue
        dernier = max(p["date"] for p in pts)
        if (date.fromisoformat(fin) - date.fromisoformat(dernier)).days <= RECENT:
            return s, pts, unite, url
        if garde is None or dernier > garde[4]:
            garde = (s, pts, unite, url, dernier)
    if garde is None:
        raise StationIntrouvable("aucune des stations proches n'a de série" + (f" ({erreurs[0]})" if erreurs else ""))
    return garde[:4]


def _bbox(lat, lon, deg=0.6) -> str:
    return f"{lon - deg:.4f},{lat - deg:.4f},{lon + deg:.4f},{lat + deg:.4f}"


# --------------------------------------------------------------------------- États-Unis (USGS)
USGS = "https://api.waterdata.usgs.gov/ogcapi/v1/collections"


async def _usgs(cours_d_eau, lieu, lat, lon, mesure, debut, fin):
    if lat is None or lon is None:
        raise StationIntrouvable("USGS : latitude et longitude du lieu nécessaires")
    d = await ap._get(f"{USGS}/monitoring-locations/items",
                      {"f": "json", "bbox": _bbox(lat, lon), "site_type_code": "ST", "limit": 500})
    st = []
    for f in d.get("features", []):
        pr, g = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or [None, None]
        st.append({"id": f.get("id") or pr.get("id"), "nom": pr.get("monitoring_location_name"), "riviere": "",
                   "lat": g[1], "lon": g[0]})
    code = "00060" if mesure == "debit" else "00065"

    async def lire(s):
        # seconde sonde (Memphis) : beaucoup de stations ne publient pas de MOYENNE journalière de hauteur, seulement le
        # maximum ou le minimum du jour ; on essaie moyenne, puis maximum, puis minimum
        for stat, nom_stat in (("00003", "moyenne"), ("00001", "maximum"), ("00002", "minimum")):
            pts, url, params = [], f"{USGS}/daily/items", {
                "f": "json", "monitoring_location_id": s["id"], "parameter_code": code, "statistic_id": stat,
                "datetime": f"{debut}/{fin}", "limit": 10000}
            unite = None
            for _ in range(20):                            # pagination (liens « next »)
                d = await ap._get(url, params)
                for f in d.get("features", []):
                    pr = f.get("properties") or {}
                    unite = unite or pr.get("unit_of_measure")
                    pts.append({"date": ap._jour(pr.get("time")), "valeur": ap._num(pr.get("value"))})
                nxt = [l.get("href") for l in d.get("links", []) if l.get("rel") == "next"]
                if not nxt:
                    break
                url, params = nxt[0], None
            if pts or mesure == "debit":
                break
        unite = f"{unite or ('ft3/s' if mesure == 'debit' else 'ft')} ({nom_stat} du jour)"
        return (pts, unite,
                f"https://waterdata.usgs.gov/monitoring-location/{str(s['id']).replace('USGS-', '')}/")
    s, pts, unite, url = await meilleure(candidats(st, cours_d_eau, lieu, lat, lon), lire, fin)
    return s, pts, unite, url


# --------------------------------------------------------------------------- Allemagne (PEGELONLINE)
PEGEL = "https://www.pegelonline.wsv.de/webservices/rest-api/v2"


# noms allemands des cours d'eau (PEGELONLINE ne connaît qu'eux)
NOMS_DE = {"rhine": "rhein", "rhin": "rhein", "danube": "donau", "moselle": "mosel", "meuse": "maas", "oder": "oder",
           "odra": "oder", "elbe": "elbe", "weser": "weser", "main": "main", "neckar": "neckar", "ems": "ems",
           "saar": "saar", "sarre": "saar", "lahn": "lahn", "havel": "havel", "spree": "spree", "fulda": "fulda"}


def nom_allemand(cours_d_eau: str) -> str:
    mots = _mots_riviere(cours_d_eau)
    return " ".join(NOMS_DE.get(m, m) for m in mots) or cours_d_eau


async def _pegelonline(cours_d_eau, lieu, lat, lon, mesure, debut, fin):
    if mesure != "hauteur":
        raise StationIntrouvable("PEGELONLINE : hauteurs d'eau seulement (pas de débits publiés)")
    cours_d_eau = nom_allemand(cours_d_eau)
    mots = _mots_riviere(cours_d_eau)
    d = await ap._get(f"{PEGEL}/stations.json", {"waters": (mots[0] if mots else cours_d_eau).upper(),
                                                  "includeTimeseries": "true"})
    st = [{"id": x.get("uuid"), "nom": x.get("longname") or x.get("shortname"),
           "riviere": (x.get("water") or {}).get("longname") or (x.get("water") or {}).get("shortname") or "",
           "lat": x.get("latitude"), "lon": x.get("longitude")}
          for x in (d if isinstance(d, list) else []) if any(t.get("shortname") == "W" for t in x.get("timeseries") or [])]
    jours = max(1, min(31, (date.today() - date.fromisoformat(debut)).days))

    async def lire(s):
        m = await ap._get(f"{PEGEL}/stations/{s['id']}/W/measurements.json", {"start": f"P{jours}D"})
        par_jour: dict[str, list[float]] = {}
        for x in (m if isinstance(m, list) else []):
            j, v = ap._jour(x.get("timestamp")), ap._num(x.get("value"))
            if j and v is not None:
                par_jour.setdefault(j, []).append(v)
        pts = [{"date": j, "valeur": round(sum(v) / len(v), 1)} for j, v in sorted(par_jour.items())]
        return pts, "cm (moyenne du jour des relevés au quart d'heure)", f"https://www.pegelonline.wsv.de/gast/stammdaten?pegelnr={s['id']}"
    return await meilleure(candidats(st, cours_d_eau, lieu, lat, lon), lire, fin)


# --------------------------------------------------------------------------- France (Hub'Eau)
HUBEAU = "https://hubeau.eaufrance.fr/api/v2/hydrometrie"


async def _hubeau(cours_d_eau, lieu, lat, lon, mesure, debut, fin):
    p = {"format": "json", "size": 500, "en_service": "true",
         "fields": "code_station,libelle_station,libelle_cours_eau,longitude_station,latitude_station"}
    if lat is not None and lon is not None:
        p["bbox"] = _bbox(lat, lon, 0.5)
    else:
        p["libelle_cours_eau"] = cours_d_eau
    d = await ap._get(f"{HUBEAU}/referentiel/stations", p)
    st = [{"id": x.get("code_station"), "nom": x.get("libelle_station"), "riviere": x.get("libelle_cours_eau") or "",
           "lat": x.get("latitude_station"), "lon": x.get("longitude_station")} for x in d.get("data", [])]
    grandeur = "QmnJ" if mesure == "debit" else "HIXnJ"
    unite = "m³/s (moyenne du jour)" if mesure == "debit" else "m (hauteur maximale du jour)"

    async def lire(s):
        # sonde du 2026-12-05 : certaines stations (Tarascon) ne publient rien à leur code ; la série est alors au code
        # du site (8 premiers caractères)
        for code in dict.fromkeys([s["id"], str(s["id"])[:8]]):
            pts, url, params = [], f"{HUBEAU}/obs_elab", {"code_entite": code, "grandeur_hydro_elab": grandeur,
                                                          "date_debut_obs_elab": debut, "date_fin_obs_elab": fin,
                                                          "size": 5000}
            for _ in range(12):                            # pagination (champ « next » ; pages de 5 000 : la
                                                           # seconde sonde a expiré sur une page de 20 000)
                d = await ap._get(url, params)
                for x in d.get("data", []):
                    v = ap._num(x.get("resultat_obs_elab"))
                    pts.append({"date": ap._jour(x.get("date_obs_elab")),
                                "valeur": v / 1000.0 if v is not None else None})   # l/s → m³/s ; mm → m
                if not d.get("next"):
                    break
                url, params = d["next"], None
            if pts:
                return pts, unite, f"https://www.hydro.eaufrance.fr/stationhydro/{s['id']}/fiche"
        return [], unite, ""
    return await meilleure(candidats(st, cours_d_eau, lieu, lat, lon), lire, fin)


# --------------------------------------------------------------------------- Royaume-Uni (Environment Agency)
EA = "https://environment.data.gov.uk/hydrology"


async def _ea(cours_d_eau, lieu, lat, lon, mesure, debut, fin):
    if lat is None or lon is None:
        raise StationIntrouvable("Environment Agency : latitude et longitude du lieu nécessaires")
    prop = "waterFlow" if mesure == "debit" else "waterLevel"
    d = await ap._get(f"{EA}/id/stations.json", {"lat": lat, "long": lon, "dist": RAYON_KM, "observedProperty": prop,
                                                  "_limit": 200})
    st = []
    for x in d.get("items", []):
        st.append({"id": x.get("@id"), "nom": x.get("label"), "riviere": x.get("riverName") or "",
                   "lat": x.get("lat"), "lon": x.get("long"), "mesures": x.get("measures") or []})
    async def lire(s):
        mes = [m.get("@id") for m in s.get("mesures", []) if isinstance(m, dict)
               and str(m.get("@id", "")).find("-86400-") > 0
               and (prop.lower()[5:] in str(m.get("@id", "")).lower() or prop in str(m.get("parameter", "")))]
        if not mes:
            return [], "", ""
        d = await ap._get(f"{mes[0]}/readings.json", {"mineq-date": debut, "max-date": fin, "_limit": 200000})
        pts = [{"date": ap._jour(x.get("date")), "valeur": ap._num(x.get("value"))} for x in d.get("items", [])]
        return pts, "m³/s (moyenne du jour, série validée : quelques semaines de retard)" if mesure == "debit" \
            else "m (journalier, série validée : quelques semaines de retard)", str(s["id"])
    return await meilleure(candidats(st, cours_d_eau, lieu, lat, lon), lire, fin)


# --------------------------------------------------------------------------- Canada (ECCC)
ECCC = "https://api.weather.gc.ca/collections"


async def _eccc(cours_d_eau, lieu, lat, lon, mesure, debut, fin):
    if lat is None or lon is None:
        raise StationIntrouvable("ECCC : latitude et longitude du lieu nécessaires")
    d = await ap._get(f"{ECCC}/hydrometric-stations/items", {"f": "json", "bbox": _bbox(lat, lon), "limit": 500})
    st = []
    for f in d.get("features", []):
        pr, g = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates") or [None, None]
        st.append({"id": pr.get("STATION_NUMBER"), "nom": pr.get("STATION_NAME"), "riviere": "", "lat": g[1], "lon": g[0]})
    champ = "DISCHARGE" if mesure == "debit" else "LEVEL"
    return await meilleure(candidats(st, cours_d_eau, lieu, lat, lon), lambda s: _eccc_serie(s, champ, mesure, debut, fin), fin)


async def _eccc_serie(s, champ, mesure, debut, fin):
    pts = []
    d = await ap._get(f"{ECCC}/hydrometric-daily-mean/items", {"f": "json", "STATION_NUMBER": s["id"],
                                                               "datetime": f"{debut}/{fin}", "limit": 10000})
    for f in d.get("features", []):
        pr = f.get("properties") or {}
        pts.append({"date": ap._jour(pr.get("DATE")), "valeur": ap._num(pr.get(champ))})
    vus = {p["date"] for p in pts}
    try:                                                    # derniers jours : temps réel (30 jours), moyenne du jour
        d = await ap._get(f"{ECCC}/hydrometric-realtime/items", {"f": "json", "STATION_NUMBER": s["id"], "limit": 10000})
        par_jour: dict[str, list[float]] = {}
        for f in d.get("features", []):
            pr = f.get("properties") or {}
            j, v = ap._jour(pr.get("DATETIME")), ap._num(pr.get(champ))
            if j and v is not None and j not in vus:
                par_jour.setdefault(j, []).append(v)
        pts += [{"date": j, "valeur": round(sum(v) / len(v), 3)} for j, v in sorted(par_jour.items())]
    except ap.ErreurSource:
        pass
    return pts, "m³/s (moyenne du jour)" if mesure == "debit" else "m (moyenne du jour)", \
        f"https://wateroffice.ec.gc.ca/report/historical_e.html?stn={s['id']}"


AGENCES = {"US": ("USGS", _usgs), "DE": ("PEGELONLINE (WSV)", _pegelonline), "FR": ("Hub'Eau (eaufrance)", _hubeau),
           "GB": ("Environment Agency (Hydrology)", _ea), "UK": ("Environment Agency (Hydrology)", _ea),
           "CA": ("Environnement et Changement climatique Canada", _eccc)}


async def rivieres(pays: str, cours_d_eau: str, lieu: str | None = None, latitude: float | None = None,
                   longitude: float | None = None, mesure: str = "debit", debut: str | None = None,
                   avant: date | None = None) -> dict:
    code = str(pays or "").strip().upper()[:2]
    if code not in AGENCES:
        raise ap.ErreurSource(f"rivières : pays {pays!r} non couvert (couverts : {', '.join(PAYS)})")
    mesure = "hauteur" if _plat(mesure).startswith(("hauteur", "niveau", "level", "stage", "height", "pegel")) else "debit"
    fin = avant or datetime.now(timezone.utc).date()
    debut = ap._jour(debut) or (fin - timedelta(days=365 * 10)).isoformat()
    lat = ap._num(latitude)
    lon = ap._num(longitude)
    nom, fn = AGENCES[code]
    s, pts, unite, url = await fn(cours_d_eau, lieu, lat, lon, mesure, debut, fin.isoformat())
    pts = [p for p in pts if p.get("date") and p.get("valeur") is not None]
    dist = s.get("distance_km")
    titre = (f"{'débit' if mesure == 'debit' else 'hauteur d’eau'} · {s.get('nom')} ({s.get('riviere') or cours_d_eau})"
             f" · station {s.get('id')}" + (f", à {dist:.0f} km de {lieu}" if dist == dist and dist is not None and lieu else "")
             + f" · unité : {unite}")
    return ap._releve(nom, titre, url, pts, avant, debut, station=s.get("id"), unite=unite)
