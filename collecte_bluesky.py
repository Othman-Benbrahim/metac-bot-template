"""Veille Bluesky par tranches de 6 heures (2026-12-10 ; plan validé par l'auteur à 12 h 15 et 12 h 16, sonde du même
jour : robots.txt permet tout, API publique lisible sans compte, recherche refusée sans compte (403), flux public
« Jetstream » ≈ 42 messages par seconde, 36 heures d'historique rejouables).

Pas de programme toujours allumé : toutes les 6 heures, la tâche se reconnecte au flux public, REPREND au dernier
message traité (curseur), rattrape la tranche écoulée en accéléré, enregistre des comptes et se déconnecte. Une tâche
sautée est rattrapée par la suivante tant que le retard reste sous 36 heures ; au-delà, le trou est noté.

AUCUN TEXTE DE MESSAGE N'EST GARDÉ : le texte reste en mémoire le temps du comptage. Trois sorties :
A. COMPTES suivis (registre/bluesky-comptes.csv) : départ = les comptes dont l'identifiant est le nom de domaine d'une de
   nos sources (« reuters.com », « apnews.com » : identité garantie par le domaine). Pour chacun de leurs messages :
   compte, heure, type (message, réponse, citation, relais), compte cité ou relayé s'il est suivi (sinon « ~ », jamais
   le nom d'un particulier), site lié. Extension mensuelle : au plus 10 comptes relayés ou cités au moins 5 fois sur
   30 jours par au moins 2 comptes suivis, et seulement si leur identifiant est un nom de domaine (pas *.bsky.social).
   Muets après 30 jours sans message (le silence est une donnée).
B. SUJETS (ceux des pics d'attention : moments de décision, entités et thèmes de la carte ; plus les termes des
   questions Metaculus du bot) : nombre de messages par heure qui contiennent un mot du sujet ; plus le volume total et
   par langue de chaque heure, pour ramener les comptes au volume du réseau.
C. SITES CITÉS (proposition de l'auteur, 12 h 01) : domaine de chaque lien partagé sur tout le réseau, par jour, avec
   le nombre de comptes différents (comptés par empreinte salée sur le serveur, 8 jours, jamais publiée). Un site cité
   par au moins 20 comptes différents en 7 jours, absent de nos sources, devient une SOURCE PROPOSÉE (flux lisible et
   robots.txt vérifiés par decouverte_sources.trouver_flux) : l'auteur ajoute ou refuse sur sa page. Liens raccourcis
   (bit.ly, reut.rs…) ouverts pour trouver le vrai site (au plus 300 par passage, robots.txt respecté). Réseaux sociaux,
   plateformes vidéo et raccourcisseurs écartés.
Relevés (registre/bluesky-releves.csv) : début et fin de la tranche couverte, messages lus, trou éventuel ; une coupure
ne doit jamais passer pour un silence ou une chute d'attention.

    uv run --with websockets==13.1 python collecte_bluesky.py
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

REG = Path("registre")
# 2026-12-10, après le premier passage (≈ 460 messages par seconde au rattrapage, soit ≈ 16 min pour 3 heures) : la
# collecte tourne HORS du verrou commun des tâches (serveur/bluesky.sh, son propre verrou) et écrit ses fichiers
# publics dans ~/alphabet/bluesky/public ; une tâche courte les recopie dans registre/ et les publie.
PUBLIC = Path(os.environ.get("BLUESKY_PUBLIC") or REG)
COMPTES = PUBLIC / "bluesky-comptes.csv"
RELEVES = PUBLIC / "bluesky-releves.csv"
DOSSIER = PUBLIC / "bluesky"
PRIVE = Path(os.environ.get("BLUESKY_PRIVE") or Path.home() / "alphabet" / "bluesky")
JETSTREAM = "wss://jetstream2.us-east.bsky.network/subscribe"
API = "https://public.api.bsky.app/xrpc/"
TRANCHE_DEPART_H = 6
LOOKBACK_H = 35               # le flux garde 36 h ; on reste une heure en dessous
BUDGET_S = 40 * 60           # au-delà, la suite au passage suivant (hors du verrou commun depuis le 2026-12-10)
SEUIL_COMPTES, FENETRE_JOURS, MAX_PROPOSITIONS = 20, 7, 5
MAX_RACCOURCIS = 300
MIN_COMPTES_JOUR = 2          # sites gardés dans le fichier public d'un jour : cités par au moins 2 comptes ce jour-là
RACCOURCISSEURS = {"bit.ly", "reut.rs", "t.co", "buff.ly", "dlvr.it", "ow.ly", "trib.al", "tinyurl.com", "apne.ws",
                   "ift.tt", "lnkd.in", "wp.me", "bbc.in", "nyti.ms", "on.ft.com", "econ.st", "wapo.st", "cnn.it",
                   "aje.io", "n.pr", "bloom.bg", "politi.co", "cbsn.ws", "nbcnews.to", "abcn.ws", "fxn.ws", "hill.cm",
                   "trib.in", "lemde.fr", "l.leparisien.fr", "shorturl.at", "rb.gy", "is.gd", "s.id", "tiny.cc",
                   "share.google", "flip.it", "spoti.fi", "amzn.to", "go.nature.com", "dlvr.it", "zpr.io"}
ECARTES = re.compile(r"(^|\.)(bsky\.app|bsky\.social|youtube\.com|youtu\.be|twitter\.com|x\.com|instagram\.com|"
                     r"facebook\.com|fb\.watch|tiktok\.com|threads\.net|threads\.com|reddit\.com|redd\.it|t\.me|"
                     r"discord\.gg|discord\.com|twitch\.tv|spotify\.com|soundcloud\.com|giphy\.com|tenor\.com|"
                     r"linktr\.ee|patreon\.com|ko-fi\.com|vimeo\.com|music\.apple\.com|podcasts\.apple\.com|"
                     r"mastodon\.social|tumblr\.com|pinterest\.com|imgur\.com|gofundme\.com|linkedin\.com|"
                     r"google\.com|goo\.gl|apple\.com|amazon\.com|ebay\.com|etsy\.com|wikipedia\.org|klipy\.com|"
                     r"flickr\.com|deviantart\.com|itch\.io|steampowered\.com|bandcamp\.com|archive\.org|"
                     r"archive\.ph|archive\.today)$|^(static|cdn|media|img|images|i|v)\.")   # 2026-12-10 : hébergeurs d'images
INTERDITS = re.compile(r"polymarket|kalshi|manifold|metaculus|predictit|betfair|oddschecker|bet365|draftkings|"
                       r"fanduel|smarkets|casino|gambl", re.I)
CHAMPS_COMPTES = ["handle", "did", "groupe", "origine", "ajoute_le", "statut", "dernier_message"]


# ---------- petites fonctions ----------

def maintenant_us() -> int:
    return int(time.time() * 1_000_000)


def heure_de(us: int) -> str:
    return datetime.fromtimestamp(us / 1e6, timezone.utc).strftime("%Y-%m-%dT%H")


def domaine(url: str) -> str:
    try:
        d = urlparse(url if "://" in url else "https://" + url).netloc.lower().split(":")[0]
    except ValueError:
        return ""
    return d[4:] if d.startswith("www.") else d


def plat(texte: str) -> list[str]:
    """Mots en minuscules, sans accents (comme l'index plein texte : remove_diacritics)."""
    t = unicodedata.normalize("NFKD", (texte or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return re.findall(r"\w+", t)


def empreinte(did: str, sel: str) -> str:
    return hashlib.sha256((sel + did).encode()).hexdigest()[:16]


def did_de(uri: str) -> str:
    m = re.match(r"at://(did:[^/]+)/", uri or "")
    return m.group(1) if m else ""


# ---------- sujets (B) ----------

class Sujets:
    """Repère les sujets dans un texte : un message compte une fois par sujet."""

    def __init__(self, sujets: list[dict]):
        self.ids = []
        self.index: dict[str, list[tuple[tuple[str, ...], int]]] = defaultdict(list)
        for i, s in enumerate(sujets):
            self.ids.append(s["id"])
            for m in s.get("mots") or []:
                toks = tuple(plat(m))
                if toks and not (len(toks) == 1 and len(toks[0]) <= 3 and not m.strip().isupper()):
                    self.index[toks[0]].append((toks, i))

    def trouver(self, texte: str) -> set[int]:
        toks = plat(texte)
        out = set()
        for k, t in enumerate(toks):
            for phrase, i in self.index.get(t, ()):
                if i not in out and tuple(toks[k:k + len(phrase)]) == phrase:
                    out.add(i)
        return out


def charger_sujets(auj: date) -> list[dict]:
    out = []
    try:
        import attention
        out += [{"id": s["id"], "mots": attention.utiles(s["mots"])} for s in attention.sujets(auj)]
    except Exception as e:
        print(f"sujets de l'attention : {type(e).__name__}")
    try:
        for l in (REG / "questions-acteurs.jsonl").read_text(encoding="utf-8").splitlines():
            q = json.loads(l)
            if q.get("termes") and str(q.get("fin") or "9999") >= auj.isoformat():
                out.append({"id": f"question:{q.get('question_id')}", "mots": q["termes"][:8]})
    except (OSError, ValueError):
        pass
    return out


# ---------- comptes (A) ----------

def lire_comptes() -> list[dict]:
    try:
        return list(csv.DictReader(COMPTES.open(encoding="utf-8")))
    except OSError:
        return []


def ecrire_comptes(L: list[dict]) -> None:
    COMPTES.parent.mkdir(parents=True, exist_ok=True)
    with COMPTES.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS_COMPTES)
        w.writeheader()
        for x in L:
            w.writerow({k: x.get(k, "") for k in CHAMPS_COMPTES})


def domaines_sources(auj: date) -> set[str]:
    """Domaines de nos sources : flux suivis et sites du puits des 30 derniers jours."""
    out = set()
    try:
        for r in csv.DictReader((REG / "rss-sante.csv").open(encoding="utf-8")):
            out.add(domaine(r.get("url", "")))
    except OSError:
        pass
    try:
        import puits
        out |= {r.get("d", "") for r in puits.charger(auj - timedelta(days=30), auj)}
    except Exception:
        pass
    return {d for d in out if d and "." in d}


def appel_api(client, methode: str, **p) -> dict | None:
    import politesse
    time.sleep(0.5)
    try:
        r = client.get(API + methode, params=p, headers={"User-Agent": politesse.UA}, timeout=20)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def semer_comptes(client, comptes: list[dict], auj: date, essayes: dict, maxi: int = 400) -> int:
    """Comptes dont l'identifiant est le domaine d'une de nos sources. Les domaines sans compte sont réessayés après
    30 jours (fichier privé)."""
    connus = {x["handle"] for x in comptes}
    n = 0
    for d in sorted(domaines_sources(auj)):
        if n >= maxi:
            break
        if d in connus or essayes.get(d, "") > (auj - timedelta(days=30)).isoformat():
            continue
        essayes[d] = auj.isoformat()
        n += 1
        r = appel_api(client, "com.atproto.identity.resolveHandle", handle=d)
        if r and r.get("did"):
            comptes.append({"handle": d, "did": r["did"], "groupe": d, "origine": "domaine d'une source",
                            "ajoute_le": auj.isoformat(), "statut": "actif", "dernier_message": ""})
    return n


def etendre_comptes(client, comptes: list[dict], cites: dict, auj: date) -> list[str]:
    """Une fois par mois : comptes relayés ou cités ≥ 5 fois sur 30 jours par ≥ 2 comptes suivis, identifiant = nom de
    domaine. Au plus 10."""
    suivis = {x["did"] for x in comptes}
    depuis = (auj - timedelta(days=30)).isoformat()
    candidats = []
    for did, evs in cites.items():
        evs = [e for e in evs if e[0] >= depuis]
        if did in suivis or len(evs) < 5 or len({e[1] for e in evs}) < 2:
            continue
        candidats.append((len(evs), did))
    ajoutes = []
    for _, did in sorted(candidats, reverse=True):
        if len(ajoutes) >= 10:
            break
        p = appel_api(client, "app.bsky.actor.getProfile", actor=did)
        h = (p or {}).get("handle", "")
        if not h or h.endswith(".bsky.social") or h == "handle.invalid" or "." not in h:
            continue
        comptes.append({"handle": h, "did": did, "groupe": "relayé", "origine": "relais et citations",
                        "ajoute_le": auj.isoformat(), "statut": "actif", "dernier_message": ""})
        ajoutes.append(h)
    return ajoutes


# ---------- fichiers mensuels (comptes seulement) ----------

def _lire_gz(f: Path) -> list[dict]:
    try:
        with gzip.open(f, "rt", encoding="utf-8") as g:
            return list(csv.DictReader(g))
    except OSError:
        return []


def _ecrire_gz(f: Path, champs: list[str], lignes: list[dict]) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tampon = io.StringIO()
    w = csv.DictWriter(tampon, fieldnames=champs, lineterminator="\n")
    w.writeheader()
    for l in lignes:
        w.writerow(l)
    with gzip.GzipFile(f, "wb", mtime=0) as g:
        g.write(tampon.getvalue().encode("utf-8"))


def ajouter_messages(lignes: list[dict]) -> None:
    par_mois = defaultdict(list)
    for l in lignes:
        par_mois[l["heure"][:7]].append(l)
    for mois, L in par_mois.items():
        f = DOSSIER / f"messages-{mois}.csv.gz"
        _ecrire_gz(f, ["compte", "heure", "type", "cite", "site"], _lire_gz(f) + sorted(L, key=lambda x: x["heure"]))


def ajouter_termes(compte: Counter) -> None:
    """compte[(heure, sujet)] = n (sujet « __total__ » et « __langue:xx » : volumes)."""
    par_mois = defaultdict(Counter)
    for (h, s), n in compte.items():
        par_mois[h[:7]][(h, s)] += n
    for mois, C in par_mois.items():
        f = DOSSIER / f"termes-{mois}.csv.gz"
        for l in _lire_gz(f):
            C[(l["heure"], l["sujet"])] += int(l["n"])
        _ecrire_gz(f, ["heure", "sujet", "n"],
                   [{"heure": h, "sujet": s, "n": n} for (h, s), n in sorted(C.items())])


# ---------- sites (C) ----------

def ouvrir_sites() -> sqlite3.Connection:
    PRIVE.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(PRIVE / "sites.sqlite")
    c.execute("CREATE TABLE IF NOT EXISTS cite (jour TEXT, domaine TEXT, compte TEXT, n INTEGER, "
              "PRIMARY KEY (jour, domaine, compte))")
    return c


def enregistrer_sites(c, vus: Counter) -> None:
    """vus[(jour, domaine, empreinte)] = nombre de messages."""
    c.executemany("INSERT INTO cite VALUES (?, ?, ?, ?) ON CONFLICT(jour, domaine, compte) DO UPDATE SET n = n + excluded.n",
                  [(j, d, e, n) for (j, d, e), n in vus.items()])
    c.commit()


def publier_sites(c, jours: set[str]) -> None:
    """Fichier public des jours touchés : domaine, messages, comptes différents (≥ MIN_COMPTES_JOUR)."""
    par_mois = defaultdict(set)
    for j in jours:
        par_mois[j[:7]].add(j)
    for mois, js in par_mois.items():
        f = DOSSIER / f"sites-{mois}.csv.gz"
        garde = [l for l in _lire_gz(f) if l["jour"] not in js]
        for j in sorted(js):
            for d, n, k in c.execute("SELECT domaine, SUM(n), COUNT(*) FROM cite WHERE jour = ? GROUP BY domaine "
                                     "HAVING COUNT(*) >= ? ORDER BY 3 DESC", (j, MIN_COMPTES_JOUR)):
                garde.append({"jour": j, "domaine": d, "messages": n, "comptes": k})
        _ecrire_gz(f, ["jour", "domaine", "messages", "comptes"], sorted(garde, key=lambda x: (x["jour"], -int(x["comptes"]))))


def candidats_sites(c, auj: date, deja: set[str]) -> list[tuple[str, int]]:
    depuis = (auj - timedelta(days=FENETRE_JOURS - 1)).isoformat()
    out = []
    for d, k in c.execute("SELECT domaine, COUNT(DISTINCT compte) FROM cite WHERE jour >= ? GROUP BY domaine "
                          "HAVING COUNT(DISTINCT compte) >= ? ORDER BY 2 DESC", (depuis, SEUIL_COMPTES)):
        racine = ".".join(d.split(".")[-2:])
        import puits
        if (d in deja or racine in deja or ECARTES.search(d) or d in RACCOURCISSEURS or INTERDITS.search(d)
                or puits.satirique(d)):
            continue
        out.append((d, k))
    return out


def proposer_sites(client, c, auj: date) -> list[str]:
    return proposer(client, auj, lambda deja: candidats_sites(c, auj, deja),
                    lambda k: f"cité sur Bluesky par {k} comptes différents en {FENETRE_JOURS} jours", "bluesky")


# 2026-12-11 (accord de l'auteur, 18 h 19 : les sites très partagés remontaient surtout du divertissement, mangas, romans
# en ligne) : un site n'est proposé que si au moins MIN_TITRES_CARTE de ses titres récents portent un mot-clé de la carte
# (sujets suivis par attention.py : moments du calendrier, entités et thèmes des Briques). Sans mots-clés lisibles ce
# jour-là, rien n'est proposé.
MIN_TITRES_CARTE = 2


def mots_carte(auj: date) -> list[re.Pattern]:
    try:
        import attention
        mots = {m.strip() for s in attention.sujets(auj) for m in attention.utiles(s.get("mots") or []) if m.strip()}
    except Exception:
        return []
    return [re.compile(r"(?<![\w])" + re.escape(m) + r"(?![\w])", re.I) for m in sorted(mots)]


def titres_carte(arts: list[dict], motifs: list[re.Pattern]) -> int:
    return sum(1 for a in arts if any(m.search(a.get("titre") or "") for m in motifs))


def proposer(client, auj: date, candidats, pourquoi, origine: str, prive: Path | None = None,
             motifs: list[re.Pattern] | None = None) -> list[str]:
    """Commun à Bluesky et Mastodon : candidats(deja) → [(domaine, compte)] ; propose au plus MAX_PROPOSITIONS sites
    dont le flux est lisible (robots.txt vérifié par trouver_flux) et qui ont publié dans la semaine."""
    import decouverte_sources as ds
    prive = prive or PRIVE
    deja = ds.connus() | domaines_sources(auj)
    try:
        proposees = json.loads(ds.PROPOSEES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        proposees = []
    deja |= {x.get("domaine", "") for x in proposees}
    rejets = _lire_json(prive / "sites-sans-flux.json", {})
    motifs = mots_carte(auj) if motifs is None else motifs
    if not motifs:
        print("propositions de sites : mots-clés de la carte illisibles, aucune proposition aujourd'hui")
        return []
    nouvelles = []
    for d, k in candidats(deja):
        if len(nouvelles) >= MAX_PROPOSITIONS:
            break
        if rejets.get(d, "") > (auj - timedelta(days=30)).isoformat():
            continue
        f = ds.trouver_flux(client, d)
        if not f:
            rejets[d] = auj.isoformat()
            continue
        url, arts = f
        recents = [a for a in arts if str(a.get("jour") or "") >= (auj - timedelta(days=7)).isoformat()]
        if not recents:                           # flux sans article de la semaine : pas proposé, réessayé dans 30 jours
            rejets[d] = auj.isoformat()
            continue
        sujet = titres_carte(recents, motifs)
        if sujet < MIN_TITRES_CARTE:              # hors des sujets de la carte : pas proposé, réessayé dans 30 jours
            rejets[d] = auj.isoformat()
            continue
        nouvelles.append({"id": d, "domaine": d, "flux": url, "pourquoi": pourquoi(k), "origine": origine,
                          "question": "", "recents": len(recents), "parlants": sujet, "questions_couvertes": 0,
                          "exemples": [{"titre": a.get("titre", "")[:200], "lien": a.get("lien", ""), "jour": a.get("jour")}
                                       for a in recents[:5]], "date": auj.isoformat(),
                          "statut": "proposee"})
    if nouvelles:
        ds.PROPOSEES.parent.mkdir(parents=True, exist_ok=True)
        ds.PROPOSEES.write_text(json.dumps(proposees + nouvelles, ensure_ascii=False, indent=1), encoding="utf-8")
    prive.mkdir(parents=True, exist_ok=True)
    (prive / "sites-sans-flux.json").write_text(json.dumps(rejets, ensure_ascii=False), encoding="utf-8")
    return [x["domaine"] for x in nouvelles]


def ouvrir_raccourcis(client, liens: list[tuple[str, str, str]]) -> Counter:
    """liens : (url courte, jour, empreinte) → Counter[(jour, vrai domaine, empreinte)]. robots.txt respecté."""
    import politesse
    out = Counter()
    fin = time.monotonic() + 5 * 60
    for url, jour, e in liens[:MAX_RACCOURCIS]:
        if time.monotonic() > fin:
            break
        try:
            if not politesse.autorise(client, url):
                continue
            time.sleep(0.5)
            r = client.head(url, headers={"User-Agent": politesse.UA}, timeout=15, follow_redirects=True)
            d = domaine(str(r.url))
            if d and d not in RACCOURCISSEURS:
                out[(jour, d, e)] += 1
        except Exception:
            continue
    return out


# ---------- lecture d'une tranche du flux ----------

def liens_du_message(rec: dict) -> list[str]:
    out = []
    emb = rec.get("embed") or {}
    for e in (emb, emb.get("media") or {}):
        u = (e.get("external") or {}).get("uri")
        if u:
            out.append(u)
    for f in rec.get("facets") or []:
        for feat in f.get("features") or []:
            if str(feat.get("$type", "")).endswith("#link") and feat.get("uri"):
                out.append(feat["uri"])
    return list(dict.fromkeys(out))


def cite_du_message(rec: dict) -> str:
    emb = rec.get("embed") or {}
    rec_q = (emb.get("record") or {})
    uri = rec_q.get("uri") or (rec_q.get("record") or {}).get("uri") or ""
    return did_de(uri)


class Tranche:
    """Accumulateurs d'une tranche ; `traiter` reçoit un événement Jetstream décodé."""

    def __init__(self, comptes: list[dict], sujets: Sujets, sel: str):
        self.par_did = {x["did"]: x for x in comptes if x.get("statut") != "disparu"}
        self.sujets, self.sel = sujets, sel
        self.messages: list[dict] = []
        self.termes: Counter = Counter()
        self.sites: Counter = Counter()
        self.raccourcis: list[tuple[str, str, str]] = []
        self.cites: list[tuple[str, str, str]] = []      # (jour, did cité, did suivi qui cite)
        self.lus = 0
        self.coupures = 0
        self.premier = self.dernier = 0

    def traiter(self, e: dict) -> None:
        us = int(e.get("time_us") or 0)
        com = e.get("commit") or {}
        if e.get("kind") != "commit" or com.get("operation") != "create" or not us:
            return
        self.premier = self.premier or us
        self.dernier = us
        did, coll, rec = e.get("did", ""), com.get("collection", ""), com.get("record") or {}
        h = heure_de(us)
        jour = h[:10]
        suivi = self.par_did.get(did)
        if coll == "app.bsky.feed.repost":
            if suivi:
                cible = did_de((rec.get("subject") or {}).get("uri", ""))
                self._message(suivi, h, "relais", cible, "", jour, did)
            return
        if coll != "app.bsky.feed.post":
            return
        self.lus += 1
        self.termes[(h, "__total__")] += 1
        for l in (rec.get("langs") or [])[:1]:
            self.termes[(h, f"__langue:{str(l)[:5]}")] += 1
        for i in self.sujets.trouver(rec.get("text") or ""):
            self.termes[(h, self.sujets.ids[i])] += 1
        liens = liens_du_message(rec)
        e_did = empreinte(did, self.sel)
        for d in dict.fromkeys(domaine(u) for u in liens):
            if not d:
                continue
            if d in RACCOURCISSEURS:
                if len(self.raccourcis) < MAX_RACCOURCIS * 3:
                    self.raccourcis.append((next(u for u in liens if domaine(u) == d), jour, e_did))
            else:
                self.sites[(jour, d, e_did)] += 1
        if suivi:
            cite = cite_du_message(rec)
            type_ = "citation" if cite else "réponse" if rec.get("reply") else "message"
            if not cite and rec.get("reply"):
                cite = did_de(((rec.get("reply") or {}).get("parent") or {}).get("uri", ""))
            site = next((domaine(u) for u in liens if domaine(u)), "")
            self._message(suivi, h, type_, cite, site, jour, did)

    def _message(self, suivi: dict, h: str, type_: str, cible: str, site: str, jour: str, did: str) -> None:
        nom_cible = self.par_did[cible]["handle"] if cible in self.par_did else ("~" if cible else "")
        if cible and cible != did and cible not in self.par_did:
            self.cites.append((jour, cible, did))
        self.messages.append({"compte": suivi["handle"], "heure": h, "type": type_, "cite": nom_cible, "site": site})
        suivi["dernier_message"] = max(suivi.get("dernier_message") or "", jour)


def lire_flux(tranche: Tranche, curseur_us: int, jusqu_us: int, budget_s: float = BUDGET_S) -> tuple[int, bool]:
    """Rejoue le flux depuis curseur_us jusqu'à jusqu_us (ou la fin du budget). Rend (dernier time_us traité, à jour)."""
    import asyncio

    import politesse
    import websockets
    url = (f"{JETSTREAM}?wantedCollections=app.bsky.feed.post&wantedCollections=app.bsky.feed.repost"
           f"&cursor={curseur_us}")

    async def boucle():
        # 2026-12-10 : le flux coupe parfois la connexion pendant un long rattrapage (premier passage : coupure après
        # 6 min) ; on se reconnecte au dernier message traité, 5 fois au plus.
        dernier, fin, coupures = curseur_us, time.monotonic() + budget_s, 0
        while time.monotonic() < fin:
            url = (f"{JETSTREAM}?wantedCollections=app.bsky.feed.post&wantedCollections=app.bsky.feed.repost"
                   f"&cursor={dernier}")
            try:
                async with websockets.connect(url, open_timeout=30, max_size=2**22,
                                              user_agent_header=politesse.UA) as ws:
                    while time.monotonic() < fin:
                        try:
                            brut = await asyncio.wait_for(ws.recv(), timeout=60)
                        except asyncio.TimeoutError:
                            return dernier, False
                        e = json.loads(brut)
                        us = int(e.get("time_us") or 0)
                        if us <= dernier:
                            continue
                        tranche.traiter(e)
                        dernier = us
                        if us >= jusqu_us:
                            return dernier, True
            except websockets.exceptions.ConnectionClosed:
                coupures += 1
                tranche.coupures = coupures
                if coupures > 5:
                    raise
                await asyncio.sleep(5)
        return dernier, False
    return asyncio.run(boucle())


# ---------- passage ----------

def _lire_json(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def noter_releve(r: dict) -> None:
    try:
        anciens = list(csv.DictReader(RELEVES.open(encoding="utf-8")))
    except OSError:
        anciens = []
    champs = list(dict.fromkeys([k for x in anciens for k in x] + list(r)))
    RELEVES.parent.mkdir(parents=True, exist_ok=True)
    with RELEVES.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=champs, restval="")
        w.writeheader()
        for x in anciens + [r]:
            w.writerow(x)


def principal() -> int:
    import httpx
    auj = datetime.now(timezone.utc).date()
    PRIVE.mkdir(parents=True, exist_ok=True)
    etat = _lire_json(PRIVE / "etat.json", {})
    sel = etat.get("sel") or hashlib.sha256(os.urandom(32)).hexdigest()
    comptes = lire_comptes()
    debut_passage = maintenant_us()
    with httpx.Client(follow_redirects=True) as client:
        essayes = _lire_json(PRIVE / "domaines-essayes.json", {})
        semes = semer_comptes(client, comptes, auj, essayes)
        (PRIVE / "domaines-essayes.json").write_text(json.dumps(essayes), encoding="utf-8")
        sujets = Sujets(charger_sujets(auj))
        curseur = int(etat.get("curseur_us") or (debut_passage - TRANCHE_DEPART_H * 3600 * 1_000_000))
        t = Tranche(comptes, sujets, sel)
        t0 = time.monotonic()
        trou_s = 0
        plancher = debut_passage - LOOKBACK_H * 3600 * 1_000_000
        if curseur < plancher:                    # plus vieux que l'historique gardé par le flux : trou noté
            trou_s, curseur = (plancher - curseur) / 1e6, plancher
        try:
            dernier, a_jour = lire_flux(t, curseur, debut_passage)
            erreur = ""
        except Exception as e:
            dernier, a_jour, erreur = max(curseur, t.dernier), False, f"{type(e).__name__}"
        if t.premier:
            trou_s += max(0, (t.premier - curseur) / 1e6 - 60)
        # écritures : publiques (comptes seulement) puis privées
        ajouter_messages(t.messages)
        ajouter_termes(t.termes)
        cs = ouvrir_sites()
        vus = t.sites + ouvrir_raccourcis(client, t.raccourcis)
        enregistrer_sites(cs, vus)
        cs.execute("DELETE FROM cite WHERE jour < ?", ((auj - timedelta(days=FENETRE_JOURS + 1)).isoformat(),))
        cs.commit()
        publier_sites(cs, {j for (j, _, _) in vus})
        proposes = proposer_sites(client, cs, auj)
        cites = _lire_json(PRIVE / "cites.json", {})
        for jour, cible, par in t.cites:
            cites.setdefault(cible, []).append([jour, par])
        depuis = (auj - timedelta(days=30)).isoformat()
        cites = {k: [e for e in v if e[0] >= depuis] for k, v in cites.items()}
        cites = {k: v for k, v in cites.items() if v}
        ajoutes = []
        if etat.get("extension") != auj.isoformat()[:7]:
            ajoutes = etendre_comptes(client, comptes, cites, auj)
            etat["extension"] = auj.isoformat()[:7]
        (PRIVE / "cites.json").write_text(json.dumps(cites), encoding="utf-8")
    for x in comptes:
        if x.get("statut") == "actif" and x.get("dernier_message") and x["dernier_message"] < depuis:
            x["statut"] = "muet"
        elif x.get("statut") == "muet" and (x.get("dernier_message") or "") >= depuis:
            x["statut"] = "actif"
    ecrire_comptes(comptes)
    etat.update({"curseur_us": dernier, "sel": sel})
    (PRIVE / "etat.json").write_text(json.dumps(etat), encoding="utf-8")
    r = {"releve": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "debut": datetime.fromtimestamp(curseur / 1e6, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "fin": datetime.fromtimestamp(dernier / 1e6, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "messages_lus": t.lus, "messages_comptes_suivis": len(t.messages), "a_jour": a_jour,
         "trou_s": round(trou_s), "duree_s": round(time.monotonic() - t0), "erreur": erreur,
         "coupures": t.coupures}
    noter_releve(r)
    print(json.dumps({**r, "comptes_suivis": sum(1 for x in comptes if x.get("statut") == "actif"),
                      "comptes_semes_essayes": semes, "comptes_ajoutes": len(ajoutes), "sites_proposes": len(proposes),
                      "sujets": len(sujets.ids)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
