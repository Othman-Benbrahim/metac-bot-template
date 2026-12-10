"""Puits de données (décision de l'auteur, 2026-11-27, 19 h 43) : notre propre index, alimenté par nos collectes,
interrogé en parallèle des moteurs externes, pour rester indépendant.

Règle de l'auteur : le LIEN, le TITRE et des MÉTADONNÉES, jamais le texte de l'article. Le texte original se relit à
la source au moment voulu (robots.txt respecté). Métadonnées : date, domaine (l'émetteur), famille du flux, pays
détectés, noms propres (anticipation.noms : la même chaîne que les mots clés de la veille anticipée), matières.

Stockage : registre/puits/AAAA-MM.jsonl.gz (un fichier par mois, ajout en fin de fichier).
Recherche : index plein texte SQLite (FTS5, intégré à Python) construit à la volée sur les mois demandés ; tri BM25.
"""
from __future__ import annotations

import gzip
import html
import json
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

ICI = Path(__file__).resolve().parent
DOSSIER = ICI / "registre" / "puits"


def domaine(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except ValueError:
        return ""


def ajouter(lignes: list[dict], dossier: Path = DOSSIER) -> int:
    """lignes : {jour, lien, titre, famille, pays, noms, matieres}. Écrit par mois ; rend le nombre écrit."""
    par_mois: dict[str, list[dict]] = {}
    for l in lignes:
        if not l.get("lien") or not l.get("titre"):
            continue
        r = {"j": l["jour"], "u": l["lien"][:500], "t": " ".join(html.unescape(l["titre"]).split())[:300], "d": domaine(l["lien"]),
             "f": l.get("famille", ""), "p": sorted(l.get("pays") or []), "n": sorted(l.get("noms") or [])[:20],
             "m": sorted(l.get("matieres") or [])}
        if l.get("date_affichee"):   # pages sans flux : date montrée par la page (métadonnée)
            r["x"] = l["date_affichee"][:40]
        par_mois.setdefault(l["jour"][:7], []).append(r)
    dossier.mkdir(parents=True, exist_ok=True)
    n = 0
    for mois, rs in par_mois.items():
        with gzip.open(dossier / f"{mois}.jsonl.gz", "at", encoding="utf-8") as f:
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
                n += 1
    return n


# --- 2026-11-28 (décision de l'auteur, 20 h 30) : nettoyage des métadonnées à la lecture, sans modèle de langue ---
# Les lignes stockées ne changent pas ; `charger` rend des lignes normalisées : pays au même format (codes ISO à deux
# lettres, y compris les noms de pays et adjectifs trouvés dans les noms), noms débarrassés des mots vides et des
# possessifs, type de la source joint d'après registre/sources-etiquettes.csv.
ALIAS_PAYS = {"russia": "RU", "russian": "RU", "russie": "RU", "ukraine": "UA", "ukrainian": "UA", "israel": "IL",
              "israeli": "IL", "iran": "IR", "iranian": "IR", "china": "CN", "chinese": "CN", "chine": "CN",
              "india": "IN", "indian": "IN", "inde": "IN", "pakistan": "PK", "pakistani": "PK", "gaza": "PS",
              "palestinian": "PS", "united states": "US", "u.s.": "US", "us": "US", "usa": "US", "american": "US",
              "états-unis": "US", "uk": "GB", "britain": "GB", "british": "GB", "royaume-uni": "GB", "france": "FR",
              "french": "FR", "germany": "DE", "german": "DE", "allemagne": "DE", "espagne": "ES", "spain": "ES",
              "spanish": "ES", "méxico": "MX", "mexico": "MX", "mexican": "MX", "brasil": "BR", "brazil": "BR",
              "turkey": "TR", "türkiye": "TR", "turquie": "TR", "taiwan": "TW", "japan": "JP", "japanese": "JP",
              "syria": "SY", "syrian": "SY", "lebanon": "LB", "yemen": "YE", "houthi": "YE", "saudi": "SA",
              "venezuela": "VE", "venezuelan": "VE", "nigeria": "NG", "nigerian": "NG", "south africa": "ZA",
              "south sudan": "SS", "sudan": "SD", "costa rica": "CR", "philippines": "PH", "indonesia": "ID",
              "kyiv": "UA", "moscow": "RU", "kremlin": "RU", "beijing": "CN", "tehran": "IR", "maroc": "MA",
              "morocco": "MA", "algérie": "DZ", "algeria": "DZ", "sénégal": "SN", "senegal": "SN"}
VIDES_NOMS = {"green", "black", "white", "red", "blue", "multiples", "sets", "apart", "others", "unique", "warum",
              "why", "how", "what", "when", "where", "who", "which", "here", "there", "this", "that", "top", "best",
              "first", "last", "next", "more", "most", "big", "new", "old", "inside", "explained", "explainer",
              "afrique", "europe", "asia", "world", "global", "monde", "mundo", "welt", "nachrichten", "noticias",
              "it", "police", "bill", "budget", "union", "european", "government", "minister", "president", "court",
              "state", "city", "party", "army", "people", "school", "market", "markets", "stocks", "live"}
_PAYS: dict[str, str] | None = None
_ETIQ: dict[str, dict] | None = None


def _pays() -> dict[str, str]:
    global _PAYS
    if _PAYS is None:
        _PAYS = {}
        f = Path(__file__).resolve().parent / "ecosystemes" / "codes-pays-fips.csv"
        try:
            import csv as _csv
            lignes = [l for l in f.open(encoding="utf-8") if not l.startswith("#")]
            for x in _csv.DictReader(lignes):
                for k in ("nom", "nom_fr"):
                    if x.get(k) and x.get("iso2"):
                        _PAYS.setdefault(x[k].strip().lower(), x["iso2"])
        except OSError:
            pass
        _PAYS.update(ALIAS_PAYS)
    return _PAYS


def nom_pays(code: str) -> str:
    """Nom français d'un code ISO à deux lettres (pour l'affichage) ; le code s'il est inconnu."""
    global _NOMS_FR
    if _NOMS_FR is None:
        _NOMS_FR = {}
        try:
            import csv as _csv
            f = Path(__file__).resolve().parent / "ecosystemes" / "codes-pays-fips.csv"
            for x in _csv.DictReader([l for l in f.open(encoding="utf-8") if not l.startswith("#")]):
                if x.get("iso2"):
                    _NOMS_FR.setdefault(x["iso2"], x.get("nom_fr") or x.get("nom") or x["iso2"])
        except OSError:
            pass
    return _NOMS_FR.get(code, code)


_NOMS_FR: dict[str, str] | None = None


def etiquette(dom: str) -> dict:
    """Étiquette d'un domaine (type, pays, langue, propriétaire), sous-domaines compris ; {} si inconnu."""
    global _ETIQ
    if _ETIQ is None:
        try:
            import csv as _csv
            f = Path(__file__).resolve().parent / "registre" / "sources-etiquettes.csv"
            _ETIQ = {r["domaine"]: r for r in _csv.DictReader(f.open(encoding="utf-8"))}
        except OSError:
            _ETIQ = {}
    while dom and dom not in _ETIQ and "." in dom:
        dom = dom.split(".", 1)[1]
    return _ETIQ.get(dom, {})


def normaliser(r: dict) -> dict:
    pays, noms = set(r.get("p") or []), []
    for n in r.get("n") or []:
        n = re.sub(r"[’']s$", "", n.strip())
        mots = [w for w in n.split() if w.lower() not in VIDES_NOMS]
        if not mots:
            continue
        n2 = " ".join(mots)
        code = _pays().get(n2.lower())
        if code:
            pays.add(code)
        elif n2 not in noms:
            noms.append(n2)
    return {**r, "n": noms, "p": sorted(pays), "type": etiquette(r.get("d", "")).get("type", "")}


# 2026-12-10 (décision de l'auteur, 15 h 48 : « aucun intérêt ») : sites satiriques écartés à la lecture du puits (donc
# du moteur, des briefs et des sources proposées) ; les lignes déjà écrites restent, elles ne sont plus rendues.
SATIRE = {"der-postillon.com", "legorafi.fr", "theonion.com", "babylonbee.com", "nordpresse.be", "lercio.it",
          "elmundotoday.com", "thebeaverton.com", "waterfordwhispersnews.com", "newsthump.com", "titanic-magazin.de",
          "dailymash.co.uk", "speld.nl", "theshovel.com.au", "clickhole.com", "nordpresse.com"}


def satirique(dom: str) -> bool:
    d = (dom or "").lower().removeprefix("www.")
    return d in SATIRE or any(d.endswith("." + s) for s in SATIRE)


def charger(depuis: date, jusqu: date, dossier: Path = DOSSIER) -> list[dict]:
    out, m = [], date(depuis.year, depuis.month, 1)
    while m <= jusqu:
        p = dossier / f"{m:%Y-%m}.jsonl.gz"
        if p.exists():
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for l in f:
                    try:
                        r = json.loads(l)
                    except ValueError:
                        continue
                    if depuis.isoformat() <= r["j"] <= jusqu.isoformat() and not satirique(r.get("d", "")):
                        out.append(normaliser(r))
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    return out


def chercher(requete: str, jusqu: date, jours: int = 30, limite: int = 20, dossier: Path = DOSSIER) -> list[dict]:
    """Les `limite` meilleurs articles (BM25 sur titre, noms, pays) publiés dans les `jours` jours avant `jusqu`
    (jamais après : pas de regard vers l'avant). Un lien vu plusieurs fois ne compte qu'une fois."""
    rs = charger(jusqu - timedelta(days=jours), jusqu, dossier)
    if not rs:
        return []
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE a USING fts5(t, n, p, i UNINDEXED, tokenize='unicode61 remove_diacritics 2')")
    vus = {}
    for i, r in enumerate(rs):
        if r["u"] in vus:
            continue
        vus[r["u"]] = i
        db.execute("INSERT INTO a VALUES (?,?,?,?)", (r["t"], " ".join(r["n"]), " ".join(r["p"]), i))
    mots = [w for w in "".join(c if c.isalnum() else " " for c in requete).split() if len(w) >= 3]
    if not mots:
        return []
    q = " OR ".join(f'"{w}"' for w in mots)
    try:
        res = db.execute("SELECT i, bm25(a) FROM a WHERE a MATCH ? ORDER BY bm25(a) LIMIT ?", (q, limite)).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{**rs[i], "score": round(-s, 3)} for i, s in res]
