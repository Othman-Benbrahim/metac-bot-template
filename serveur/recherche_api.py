"""Service de recherche du serveur Oracle, pour la page de recherche de la carte (2026-12-05).

Décision de l'auteur du 2026-12-05, 14 h 13 : page à part, protégée par une CLÉ SECRÈTE (secret GitHub RECHERCHE_CLE,
recopié sur le serveur par l'installateur). Écoute sur 127.0.0.1 seulement : l'accès depuis internet passera par un
tunnel chiffré (étape 2), jamais par un port ouvert.

- GET  /api/recherche?q=…&n=200&espace=actualite|veille|officiel&tri=recents|utiles   (en-tête X-Cle) → {"resultats": [{titre, lien, date, source, genre, score, ciblee}]}
  (2026-12-06, briques : les résultats des sources ciblées par les termes passent en tête, « ciblee » vrai)
- POST /api/jugement             (en-tête X-Cle) {"q", "lien", "titre", "note": 1 | 0}, ou un signal facultatif
  {"lien", "signal": bruit | doublon | mots_faux | traduction_fausse, "annule": false} → enregistré dans
  ~/alphabet/recherche/jugements.jsonl (hors dépôt public : les requêtes de l'auteur ne sont pas publiées)
- GET  /api/nuages               (en-tête X-Cle) → {"gauche": [10 termes à noter], "droite": {"termes": [un par question], "off": {famille: [questions sans résultat]}}}
- GET  /api/fil?vus=…            (en-tête X-Cle) → cartes à noter pour le fil (sources, résultats de questions, termes)
- GET  /api/sources-proposees     (en-tête X-Cle) → sources proposées par la découverte, en attente de décision
- POST /api/source                (en-tête X-Cle) {"id", "decision": ajouter | refuser}
- GET  /api/questions             (en-tête X-Cle) → questions ouvertes du bot à cliquer (titre, échéance, famille)
- GET  /api/question?q=…        (en-tête X-Cle) → mode question : découpage, filtres, score « utile pour trancher »
- GET  /api/bilan                (en-tête X-Cle) → ce que disent les notes déjà données (descriptif, privé)
- GET  /api/briques              (en-tête X-Cle) → catégories (familles, thèmes et entités de la carte) et propositions
- POST /api/proposition          (en-tête X-Cle) {"url", "categorie", "categorie_nom", "mots", "note"}
- GET  /api/lettres              (en-tête X-Cle) → adresses de lettres d'information et dernier courriel reçu
- POST /api/lettre               (en-tête X-Cle) {"action": creer | supprimer, "nom", "categorie", "site", "local"}
- GET  /api/lettres/secret       (en-tête X-Cle) → mot de passe à coller dans le programme Cloudflare
- POST /api/courriel             (en-têtes X-Lettre-Secret, X-Destinataire) courriel brut transmis par Cloudflare
- GET  /api/apports              (en-tête X-Cle) → apports de l'auteur sur la carte des mécanismes (privé)
- GET  /api/releves, /api/releve?date=…  (en-tête X-Cle) → relevés de la carte (fichier Markdown à transmettre)
- POST /api/apport               (en-tête X-Cle) {"cible", "cible_nom", "type", "texte", "valeur", "echeance", "statut_propose"}
- GET  /api/moments              (en-tête X-Cle) → registre des moments de décision (J-7 à J+120) et moments proposés
- POST /api/moment               (en-tête X-Cle) {"date", "evenement", "famille", "pays", "source", "mots"} (privé)
- GET  /api/probables            (en-tête X-Cle) → liste du jour des questions probables et pics d'attention
- GET  /api/possibles            (en-tête X-Cle) → pistes du moteur interne des questions possibles (titres, privé)
- GET  /api/etat                 → {"ok": true, "documents": N} (sans clé, aucune donnée)
Au plus 30 requêtes par minute et par adresse ; seule la page de l'auteur (github.io) peut l'appeler (CORS).
    uv run python serveur/recherche_api.py
"""
from __future__ import annotations

import hmac
import json
import os
import re
import sys
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recherche_index as ri  # noqa: E402
import recherche_nuages as rn  # noqa: E402
import recherche_boucle as rb  # noqa: E402
import recherche_question as rq  # noqa: E402
import recherche_briques as rbq  # noqa: E402

PORT = int(os.environ.get("ALPHABET_RECHERCHE_PORT") or 8787)
ORIGINES = {"https://othman-benbrahim.github.io"} | {o for o in (os.environ.get("ALPHABET_RECHERCHE_ORIGINES") or "").split(",") if o}
JUGEMENTS = ri.INDEX.parent / "jugements.jsonl"
AFFICHAGES = ri.INDEX.parent / "affichages.jsonl"
CORRECTIONS = ri.INDEX.parent / "corrections.jsonl"
SOURCES_PROPOSEES = ri.INDEX.parent / "sources-proposees.json"   # 2026-12-06 : découverte de sources (privé)
APPORTS = ri.INDEX.parent / "apports-carte.jsonl"   # 2026-12-06, 17 h 16 : apports sur la carte des mécanismes
TYPES_APPORT = ("commentaire", "evolution", "chiffre", "plausibilite", "mecanisme", "hypothese", "statut")
EVOLUTIONS = ("s_intensifie", "stable", "s_apaise")
STATUTS_HYP = ("non_verifiee", "en_test", "validee_test", "validee_metaculus", "rejetee", "sans_verdict", "regle")


def valider_apport(d: dict) -> dict:
    """Contrôle un apport : cible (« noeud:… » ou « hyp:… »), type, et les champs propres au type. Un jugement
    d'évolution porte sur 30 jours ; un chiffre est une probabilité (0 à 100) sur un énoncé daté, vérifiable."""
    from datetime import date, timedelta
    cible = str(d.get("cible") or "")[:200]
    assert re.match(r"^(noeud|hyp):[\w:.\-/]+", cible), "cible illisible"
    t = d.get("type")
    assert t in TYPES_APPORT, "type inconnu"
    auj = datetime.now(timezone.utc).date()
    x = {"id": f"{datetime.now(timezone.utc):%Y%m%d%H%M%S%f}", "cible": cible, "cible_nom": str(d.get("cible_nom") or "")[:200],
         "type": t, "texte": str(d.get("texte") or "").strip()[:2000], "le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if t == "evolution":
        assert d.get("valeur") in EVOLUTIONS, "évolution inconnue"
        x.update(valeur=d["valeur"], echeance=(auj + timedelta(days=30)).isoformat())
    elif t == "plausibilite":
        assert d.get("valeur") in ("plausible", "douteuse", "ne_sais_pas"), "jugement inconnu"
        x["valeur"] = d["valeur"]
    elif t == "chiffre":
        v = float(d.get("valeur"))
        assert 0 <= v <= 100, "probabilité entre 0 et 100"
        ech = date.fromisoformat(str(d.get("echeance")))
        assert ech > auj, "l'échéance doit être dans le futur"
        assert len(x["texte"]) >= 10, "énoncé trop court"
        x.update(valeur=round(v, 1), echeance=ech.isoformat())
    elif t == "statut":
        assert cible.startswith("hyp:") and d.get("statut_propose") in STATUTS_HYP, "statut proposé inconnu"
        assert len(x["texte"]) >= 5, "donne une raison"
        x["statut_propose"] = d["statut_propose"]
    else:
        assert len(x["texte"]) >= 3, "texte vide"
    return x


def lire_apports() -> list[dict]:
    out = []
    try:
        for l in APPORTS.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                continue
    except OSError:
        pass
    return out


MOMENTS_AUTEUR = ri.INDEX.parent / "moments-auteur.json"   # 2026-12-06, 18 h 29 : moments proposés par l'auteur (privé)
PROPOSITIONS = ri.INDEX.parent / "propositions-auteur.json"   # 2026-12-06 : sources proposées à la main (Briques)
SOURCES_AJOUTEES = ri.INDEX.parent / "sources-ajoutees.json"  # 2026-12-05 : découpages corrigés par l'auteur (pastilles)   # 2026-12-05 : résultats montrés (rang), privés comme les notes
INCERTAIN = -1                                       # 2026-12-05 : note « je ne sais pas » (titre incompris)
DEPOT = Path(__file__).resolve().parent.parent
ORIGINES_NOTE = {"libre", "nuage", "metaculus", "fil"}
# 2026-12-05, 20 h 17 (auteur) : signaux facultatifs en plus de oui / non. Ils décrivent l'ARTICLE (pas la recherche) :
# bruit (inutile quelle que soit la recherche), doublon, mots-clés faux, traduction fausse. Un second clic annule.
SIGNAUX = {"bruit", "doublon", "mots_faux", "traduction_fausse"}
_plongeur: dict = {}


def plongeur():
    """Petit modèle de vecteurs local (preselection.py), chargé une fois ; None s'il est indisponible."""
    if "p" not in _plongeur:
        try:
            import preselection
            _plongeur["p"] = preselection.plongeur_fastembed()
        except Exception as e:
            sys.stderr.write(f"modèle de vecteurs indisponible : {type(e).__name__}\n")
            _plongeur["p"] = None
    return _plongeur["p"]


_candidats: dict[tuple[str, str], list[str]] = {}
PAR_MINUTE = 30
_appels: dict[str, deque] = defaultdict(deque)
_verrou = threading.Lock()


def notes_donnees(q: str, chemin: Path | None = None) -> dict[str, int]:
    """Notes déjà données pour CETTE requête (même mots, sans tenir compte des majuscules) : lien → 1 | 0, la dernière
    compte. La pertinence dépend de la requête : un article noté pour « drones » reste à noter pour « Japon »."""
    chemin = chemin or JUGEMENTS
    cle, out = ri.norme(q), {}
    if not cle or not chemin.exists():
        return out
    for l in chemin.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if ri.norme(d.get("q") or "") == cle and d.get("note") in (0, 1, INCERTAIN):
            out[str(d.get("lien"))] = int(d["note"])
    return out


def signaux_donnes(liens: set[str], chemin: Path | None = None) -> dict[str, list[str]]:
    """Signaux en vigueur pour ces liens (toutes recherches confondues ; le dernier clic compte)."""
    chemin = chemin or JUGEMENTS
    etat: dict[tuple[str, str], bool] = {}
    if chemin.exists():
        for l in chemin.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("signal") in SIGNAUX and d.get("lien") in liens:
                etat[(d["lien"], d["signal"])] = not d.get("annule")
    out: dict[str, list[str]] = {}
    for (lien, sig), actif in etat.items():
        if actif:
            out.setdefault(lien, []).append(sig)
    return out


def _lire_json(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def sources_en_attente() -> list[dict]:
    return [x for x in _lire_json(SOURCES_PROPOSEES, []) if x.get("statut") == "proposee"]


def notes_par_question(chemin: Path | None = None) -> dict[str, int]:
    """Question normée → nombre de notes « utile pour trancher » déjà données (mode question)."""
    chemin = chemin or JUGEMENTS
    out: dict[str, set] = {}
    if chemin.exists():
        for l in chemin.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("mode") == "question" and d.get("note") in (0, 1, INCERTAIN):
                out.setdefault(ri.norme(d.get("q") or ""), set()).add(d.get("lien"))
    return {k: len(v) for k, v in out.items()}


def cle_ok(fournie: str | None, attendue: str | None) -> bool:
    return bool(attendue) and bool(fournie) and hmac.compare_digest(str(fournie), str(attendue))


def trop(ip: str, maintenant: float | None = None) -> bool:
    t = maintenant if maintenant is not None else time.monotonic()
    with _verrou:
        d = _appels[ip]
        while d and t - d[0] > 60:
            d.popleft()
        if len(d) >= PAR_MINUTE:
            return True
        d.append(t)
        return False


class Gestion(BaseHTTPRequestHandler):
    server_version = "alphabet-recherche/1"

    def log_message(self, fmt, *args):          # journal sans les requêtes (vie privée) : méthode, chemin, code
        sys.stderr.write(f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {self.command} {urlparse(self.path).path} {args[1] if len(args) > 1 else ''}\n")

    def _cors(self):
        o = self.headers.get("Origin")
        if o in ORIGINES:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "X-Cle, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _json(self, code: int, d: dict):
        b = json.dumps(d, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _garde(self) -> bool:
        ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
        if trop(ip):
            self._json(429, {"erreur": "trop de requêtes, réessayer dans une minute"})
            return False
        if not cle_ok(self.headers.get("X-Cle"), os.environ.get("RECHERCHE_CLE")):
            self._json(401, {"erreur": "clé absente ou incorrecte"})
            return False
        return True

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/etat":
            c = ri.ouvrir()
            return self._json(200, {"ok": True, "documents": c.execute("SELECT COUNT(*) FROM docs").fetchone()[0]})
        if u.path == "/api/nuages":
            if not self._garde():
                return
            espace = (parse_qs(u.query).get("espace") or ["actualite"])[0]
            espace = espace if espace in ri.ESPACES else "actualite"
            c = ri.ouvrir()
            jour = datetime.now(timezone.utc).date().isoformat()
            if (espace, jour) not in _candidats:                 # recalculé chaque jour (actualité récente)
                _candidats.clear() if len(_candidats) > 8 else None
                _candidats[(espace, jour)] = (rn.candidats_veille(DEPOT / "veille") if espace == "veille" else
                                              rn.candidats_gauche(DEPOT / "ecosystemes") + rn.candidats_titres(c))
            return self._json(200, {"jour": jour, "espace": espace,
                                    "gauche": rn.nuage_gauche(c, _candidats[(espace, jour)], rn.compter_notes(JUGEMENTS, espace),
                                                              jour, espace=espace),
                                    "droite": rn.nuage_droite(c, DEPOT / "registre" / "questions-acteurs.jsonl",
                                                              rn.compter_notes(JUGEMENTS))})
        if u.path == "/api/fil":
            if not self._garde():
                return
            import recherche_fil as rf
            c = ri.ouvrir()
            toutes, actifs = rb.lire(JUGEMENTS)
            vus = set((parse_qs(u.query).get("vus") or [""])[0].split(",")) - {""}
            return self._json(200, {"cartes": rf.composer(
                c, DEPOT / "registre" / "questions-acteurs.jsonl", sources_en_attente(), notes_donnees,
                plongeur(), rb.stats_sources(c, toutes), vus=vus, carnet=rbq.charger(),
                termes=[e["terme"] for e in rn.nuage_gauche(c, _candidats.get(("actualite", datetime.now(timezone.utc).date().isoformat()))
                                                              or rn.candidats_gauche(DEPOT / "ecosystemes"),
                                                              rn.compter_notes(JUGEMENTS), datetime.now(timezone.utc).date().isoformat())])})
        if u.path == "/api/sources-proposees":
            if not self._garde():
                return
            return self._json(200, {"sources": sources_en_attente()})
        if u.path == "/api/questions":
            if not self._garde():
                return
            return self._json(200, {"questions": rq.liste_questions(DEPOT / "registre" / "questions-acteurs.jsonl",
                                                                    notes_par_question())})
        if u.path == "/api/question":
            if not self._garde():
                return
            p = parse_qs(u.query)
            q = (p.get("q") or [""])[0][:500]
            objets = [o for o in (p.get("objets") or [""])[0].split("|") if o.strip()] if "objets" in p else None
            c = ri.ouvrir()
            toutes, actifs = rb.lire(JUGEMENTS)
            r = rq.chercher_question(c, q, 200, plongeur(), rb.stats_sources(c, toutes),
                                     registre=DEPOT / "registre" / "questions-acteurs.jsonl", objets=objets,
                                     carnet=rbq.charger())
            notes, sig = notes_donnees(q), signaux_donnes({x["lien"] for x in r["resultats"]})
            for x in r["resultats"]:
                if x["lien"] in notes:
                    x["note"] = notes[x["lien"]]
                if x["lien"] in sig:
                    x["signaux"] = sorted(sig[x["lien"]])
            bruit = [x for x in r["resultats"] if "bruit" in x.get("signaux", [])]
            r["resultats"] = [x for x in r["resultats"] if "bruit" not in x.get("signaux", [])] + bruit
            return self._json(200, {"q": q, **r, "moteur": "mode question (objets, famille, sens, source, fraîcheur)"})
        if u.path == "/api/bilan":
            if not self._garde():
                return
            return self._json(200, rn.bilan(ri.ouvrir(), JUGEMENTS))
        if u.path == "/api/briques":                    # 2026-12-06, 13 h 12 : section « Briques » de la page
            if not self._garde():
                return
            cat = _lire_json(ri.INDEX.parent / "briques-categories.json", {})
            props = _lire_json(PROPOSITIONS, [])
            return self._json(200, {**cat, "propositions": props[-300:]})
        if u.path == "/api/moments":                     # 2026-12-06, 18 h 29 : registre des moments de décision
            if not self._garde():
                return
            import moments
            from datetime import date as _d, timedelta as _t
            auj = _d.today()
            M = [{k: v for k, v in m.items() if not k.startswith("_")}
                 for m in moments.construire(auj - _t(days=7), auj + _t(days=120))]
            perso = [m for m in _lire_json(MOMENTS_AUTEUR, []) if m.get("date", "") >= (auj - _t(days=7)).isoformat()]
            return self._json(200, {"moments": sorted(M + perso, key=lambda m: m["date"]), "familles": list(moments.FAMILLE_LISTE)})
        if u.path == "/api/probables":                   # 2026-12-06, 20 h 06 : pistes 1 et 3 (questions probables, pics)
            if not self._garde():
                return
            L = sorted((DEPOT / "registre" / "questions-probables").glob("*.json"))
            liste = _lire_json(L[-1], {}) if L else {}
            att = _lire_json(ri.INDEX.parent / "attention.json", {})
            return self._json(200, {"liste": liste, "attention": {k: att.get(k) for k in ("date", "sujets_suivis", "regle", "pics")}})
        if u.path == "/api/possibles":                   # 2026-12-13 (proposition n°1 de l'auteur) : pistes du moteur
            if not self._garde():
                return
            return self._json(200, _lire_json(ri.INDEX.parent / "possibles-pistes.json", {}))
        if u.path == "/api/lettres":                     # 2026-12-06 : adresses de lettres d'information
            if not self._garde():
                return
            import lettres
            return self._json(200, {"domaine": lettres.DOMAINE, "adresses": lettres.lister(),
                                    "secret_pret": bool(lettres.secret(creer=False))})
        if u.path == "/api/lettres/secret":              # mot de passe à coller une fois dans le programme Cloudflare
            if not self._garde():
                return
            import lettres
            return self._json(200, {"secret": lettres.secret()})
        if u.path in ("/api/releves", "/api/releve"):    # 2026-12-06, 17 h 26 : relevés de la carte (fichiers à transmettre)
            if not self._garde():
                return
            rel = _lire_json(ri.INDEX.parent / "releves-carte.json", [])
            if u.path == "/api/releves":
                return self._json(200, {"releves": [{k: v for k, v in x.items() if k != "markdown"} for x in rel][::-1]})
            date = (parse_qs(u.query).get("date") or [""])[0]
            x = next((x for x in rel if x.get("date") == date), None)
            return self._json(200, {"nom": x["nom"], "markdown": x["markdown"]}) if x else self._json(404, {"erreur": "relevé inconnu"})
        if u.path == "/api/apports":                    # 2026-12-06, 17 h 16 : carte des mécanismes (apports privés)
            if not self._garde():
                return
            return self._json(200, {"apports": lire_apports()[-3000:]})
        if u.path != "/api/recherche":
            return self._json(404, {"erreur": "inconnu"})
        if not self._garde():
            return
        p = parse_qs(u.query)
        q = (p.get("q") or [""])[0][:300]
        try:
            n = int((p.get("n") or ["200"])[0])
        except ValueError:
            n = 200
        espace = (p.get("espace") or ["actualite"])[0]
        espace = espace if espace in ri.ESPACES else "actualite"
        tri = (p.get("tri") or [""])[0]
        tri = tri if tri in ("utiles", "pertinents") else "recents"
        c = ri.ouvrir()
        res, moteur = None, "index de nos sources (titres et mots-clés)"
        if espace == "actualite":                # 2026-12-07 : verdict du banc, la recherche hybride remplace les mots
            try:
                import recherche_hybride as rh
                pl = plongeur()
                v = rh.ouvrir_vecteurs()
                if pl and v.execute("SELECT 1 FROM vec LIMIT 1").fetchone():
                    res, moteur = rh.chercher_hybride(c, v, q, pl, n), "index de nos sources (mots + sens, fusion des rangs)"
            except Exception as e:                # repli : l'ancienne recherche par mots
                sys.stderr.write(f"recherche hybride indisponible : {type(e).__name__}\n")
        if res is None:
            res = ri.chercher(c, q, n, espace)
        notes = notes_donnees(q)
        sig = signaux_donnes({r["lien"] for r in res})
        for r in res:
            if r["lien"] in notes:
                r["note"] = notes[r["lien"]]
            if r["lien"] in sig:
                r["signaux"] = sorted(sig[r["lien"]])
        toutes, actifs = rb.lire(JUGEMENTS)      # 2026-12-05 : « bruit » en fin de liste ; tri « utiles » au choix
        res = rb.ordonner(res, rb.stats_sources(c, toutes), actifs, tri)
        res = rbq.cibler(res, rbq.charger(), rbq.cles_texte(q))   # 2026-12-06 : briques, sources ciblées d'abord
        try:                                     # 2026-12-07 : reprises et événements (evenements.py), repliés par la page
            import evenements as ev
            seuil, vecs = ev.seuil_actuel(), None
            if seuil is not None and espace == "actualite":
                import recherche_hybride as rh
                vecs = ev.vecteurs_de(rh.ouvrir_vecteurs(), [r["lien"] for r in res])
            res = ev.annoter(res, vecs, seuil)
        except Exception as e:
            sys.stderr.write(f"regroupement indisponible : {type(e).__name__}\n")
        self._json(200, {"q": q, "resultats": res, "espace": espace, "tri": tri, "moteur": moteur})

    def do_POST(self):
        chemin = urlparse(self.path).path
        if chemin == "/api/courriel":                   # 2026-12-06 : courriel transmis par le programme Cloudflare
            return self._courriel()
        if chemin not in ("/api/jugement", "/api/affichage", "/api/correction", "/api/source", "/api/proposition",
                          "/api/lettre", "/api/apport", "/api/moment"):
            return self._json(404, {"erreur": "inconnu"})
        if not self._garde():
            return
        if chemin == "/api/proposition":
            return self._proposition()
        if chemin == "/api/lettre":
            return self._lettre()
        if chemin == "/api/apport":
            return self._apport()
        if chemin == "/api/moment":
            return self._moment()
        if chemin == "/api/affichage":
            return self._affichage()
        if chemin == "/api/correction":
            return self._correction()
        if chemin == "/api/source":
            return self._source()
        try:
            taille = min(int(self.headers.get("Content-Length") or 0), 10_000)
            d = json.loads(self.rfile.read(taille) or b"{}")
            signal = d.get("signal")
            if signal is None:
                note = int(d.get("note"))
                assert note in (0, 1, INCERTAIN)
            else:
                assert signal in SIGNAUX and d.get("lien")
                note = None
        except Exception:
            return self._json(400, {"erreur": "jugement illisible"})
        ligne = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "q": str(d.get("q") or "")[:300],
                 "lien": str(d.get("lien") or "")[:600], "titre": str(d.get("titre") or "")[:400],
                 **({"note": note} if note is not None else {"signal": signal, "annule": bool(d.get("annule"))}),
                 "moteur": str(d.get("moteur") or "")[:60],
                 "origine": d.get("origine") if d.get("origine") in ORIGINES_NOTE else "libre",
                 "espace": d.get("espace") if d.get("espace") in ri.ESPACES else "actualite",
                 **contexte(d)}
        JUGEMENTS.parent.mkdir(parents=True, exist_ok=True)
        with _verrou, JUGEMENTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
        self._json(200, {"ok": True})


    def _source(self):
        """Décision de l'auteur sur une source proposée : « ajouter » (elle entre dans l'index au passage suivant) ou
        « refuser » (jamais reproposée). Fichiers privés : sources-proposees.json, sources-ajoutees.json."""
        try:
            taille = min(int(self.headers.get("Content-Length") or 0), 5_000)
            d = json.loads(self.rfile.read(taille) or b"{}")
            ident, decision = str(d.get("id") or ""), d.get("decision")
            assert ident and decision in ("ajouter", "refuser")
        except Exception:
            return self._json(400, {"erreur": "décision illisible"})
        with _verrou:
            props = _lire_json(SOURCES_PROPOSEES, [])
            x = next((x for x in props if x.get("id") == ident), None)
            if not x:
                return self._json(404, {"erreur": "source inconnue"})
            x["statut"] = "ajoutee" if decision == "ajouter" else "refusee"
            x["decision_le"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            SOURCES_PROPOSEES.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
            if decision == "ajouter":
                aj = _lire_json(SOURCES_AJOUTEES, [])
                if not any(a.get("domaine") == x["domaine"] for a in aj):
                    aj.append({"domaine": x["domaine"], "flux": x["flux"], "question": x.get("question", ""),
                               "ajoutee_le": x["decision_le"]})
                    SOURCES_AJOUTEES.write_text(json.dumps(aj, ensure_ascii=False, indent=1), encoding="utf-8")
        self._json(200, {"ok": True, "statut": x["statut"]})

    def _corps(self, maxi: int) -> dict:
        taille = min(int(self.headers.get("Content-Length") or 0), maxi)
        d = json.loads(self.rfile.read(taille) or b"{}")
        if not isinstance(d, dict):
            raise ValueError
        return d

    def _proposition(self):
        """Source trouvée à la main par l'auteur pour une catégorie (section « Briques ») ; vérifiée chaque matin par
        decouverte_sources (flux, robots.txt, titres récents), ajoutée si tout passe. Fichier privé."""
        try:
            d = self._corps(10_000)
            url = str(d.get("url") or "").strip()[:500]
            assert re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}", url, re.I)
        except Exception:
            return self._json(400, {"erreur": "adresse illisible"})
        x = {"id": f"{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{abs(hash(url)) % 10_000}", "url": url,
             "categorie": str(d.get("categorie") or "")[:200], "categorie_nom": str(d.get("categorie_nom") or "")[:200],
             "mots": _liste(d.get("mots"))[:15], "note": str(d.get("note") or "")[:300],
             "propose_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "statut": "en_attente"}
        with _verrou:
            props = _lire_json(PROPOSITIONS, [])
            props.append(x)
            PROPOSITIONS.parent.mkdir(parents=True, exist_ok=True)
            PROPOSITIONS.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
        self._json(200, {"ok": True, "proposition": x})

    def _moment(self):
        """Moment de décision proposé par l'auteur (lancement, date butoir légale, décision attendue…). Privé : jamais
        écrit dans registre/moments.csv, qui est public."""
        import moments
        from datetime import date as _d
        try:
            d = self._corps(5_000)
            jour = _d.fromisoformat(str(d.get("date") or "")[:10])
            ev = str(d.get("evenement") or "").strip()[:300]
            assert len(ev) >= 5, "décris l'événement"
            fam = d.get("famille") if d.get("famille") in moments.FAMILLE_LISTE else "Proposé par l'auteur"
            src = str(d.get("source") or "").strip()[:500]
            assert not src or re.match(r"^https?://", src), "la source doit être un lien"
        except (ValueError, AssertionError) as e:
            return self._json(400, {"erreur": str(e) or "moment illisible"})
        x = {"date": jour.isoformat(), "evenement": ev, "famille": fam, "pays": str(d.get("pays") or "")[:40],
             "source_resolution": src, "page": src, "certitude": "proposée", "origine": "auteur",
             "mots": "/".join(_liste(d.get("mots"))[:10]),
             "propose_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        with _verrou:
            L = _lire_json(MOMENTS_AUTEUR, [])
            L.append(x)
            MOMENTS_AUTEUR.parent.mkdir(parents=True, exist_ok=True)
            MOMENTS_AUTEUR.write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding="utf-8")
        self._json(200, {"ok": True, "moment": x})

    def _apport(self):
        """Apport de l'auteur sur la carte des mécanismes (privé). Le statut d'une hypothèse ne change jamais ici :
        une proposition de statut va dans le fichier, relevé deux fois par semaine et vérifié avant toute correction."""
        try:
            d = self._corps(20_000)
            x = valider_apport(d)
        except (ValueError, AssertionError) as e:
            return self._json(400, {"erreur": str(e) or "apport illisible"})
        with _verrou, APPORTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
        self._json(200, {"ok": True, "apport": x})

    def _lettre(self):
        import lettres
        try:
            d = self._corps(5_000)
            action = d.get("action")
            assert action in ("creer", "supprimer")
        except Exception:
            return self._json(400, {"erreur": "demande illisible"})
        if action == "creer":
            return self._json(200, {"ok": True, "adresse": lettres.creer(d.get("nom"), d.get("categorie"), d.get("site"))})
        return self._json(200 if lettres.supprimer(str(d.get("local") or "")) else 404, {"ok": True})

    def _courriel(self):
        import lettres
        if not lettres.secret_ok(self.headers.get("X-Lettre-Secret")):
            return self._json(401, {"erreur": "secret absent ou incorrect"})
        taille = int(self.headers.get("Content-Length") or 0)
        if taille > lettres.TAILLE_MAX:
            return self._json(413, {"erreur": "courriel trop gros"})
        code, msg = lettres.recevoir(self.headers.get("X-Destinataire") or "", self.rfile.read(taille))
        self._json(code, {"ok": code == 200, "message": msg})

    def _correction(self):
        """Découpage corrigé par l'auteur : noms lus dans la question, noms gardés ou ajoutés (privé)."""
        try:
            taille = min(int(self.headers.get("Content-Length") or 0), 10_000)
            d = json.loads(self.rfile.read(taille) or b"{}")
        except Exception:
            return self._json(400, {"erreur": "correction illisible"})
        lus, corriges = _liste(d.get("objets_lus")), _liste(d.get("objets"))
        ligne = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "q": str(d.get("q") or "")[:500],
                 "objets_lus": lus, "objets": corriges,
                 "retires": [o for o in lus if o not in corriges], "ajoutes": [o for o in corriges if o not in lus]}
        with _verrou, CORRECTIONS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
        self._json(200, {"ok": True})

    def _affichage(self):
        """Les résultats montrés à l'auteur (page de 10), avec leur rang : sans eux, on confondrait « utile » et « en haut
        de la liste ». Privé, hors du dépôt (affichages.jsonl, sauvegardé sur Hugging Face)."""
        try:
            taille = min(int(self.headers.get("Content-Length") or 0), 20_000)
            d = json.loads(self.rfile.read(taille) or b"{}")
            liens = [str(x)[:600] for x in (d.get("liens") or [])][:20]
            assert liens
        except Exception:
            return self._json(400, {"erreur": "affichage illisible"})
        ligne = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "q": str(d.get("q") or "")[:300],
                 "liens": liens, **contexte(d), "origine": d.get("origine") if d.get("origine") in ORIGINES_NOTE else "libre",
                 "espace": d.get("espace") if d.get("espace") in ri.ESPACES else "actualite"}
        with _verrou, AFFICHAGES.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
        self._json(200, {"ok": True})


def _liste(v, n=12, t=60) -> list[str]:
    return [" ".join(str(x).split())[:t] for x in (v or []) if str(x).strip()][:n] if isinstance(v, list) else []


def contexte(d: dict) -> dict:
    """Contexte d'une note ou d'un affichage (2026-12-05) : rang dans la liste, page, tri, score et champ trouvé ;
    mode « question » (la note répond à « utile pour trancher cette question ? », q = la question entière)."""
    out = {"mode": "question"} if d.get("mode") == "question" else {}
    for k in ("rang", "page", "premier_rang"):
        try:
            if d.get(k) is not None:
                out[k] = max(0, min(int(d[k]), 1000))
        except (TypeError, ValueError):
            pass
    try:
        if d.get("score") is not None:
            out["score"] = round(float(d["score"]), 3)
    except (TypeError, ValueError):
        pass
    if d.get("tri") in ("recents", "utiles"):
        out["tri"] = d["tri"]
    if d.get("champ") in ("titre", "traduction", "mots"):
        out["champ"] = d["champ"]
    if isinstance(d.get("ciblee"), bool):                # 2026-12-06 : bloc d'où vient le résultat (briques)
        out["bloc"] = "ciblee" if d["ciblee"] else "large"
    r = d.get("raisons")                                  # 2026-12-05 : le « Pourquoi » du résultat noté (mode question)
    if isinstance(r, dict):
        propre = {"objets_trouves": _liste(r.get("objets_trouves")), "mots_famille": _liste(r.get("mots_famille"))}
        for k in ("objets", "famille", "sens", "source", "fraicheur"):
            try:
                if r.get(k) is not None:
                    propre[k] = round(float(r[k]), 3)
            except (TypeError, ValueError):
                pass
        if r.get("exploration"):
            propre["exploration"] = True
            if r.get("motif_exclusion") in ("hors de la fenêtre de dates", "aucun nom de la question",
                                            "pas assez de noms de la question"):
                propre["motif_exclusion"] = r["motif_exclusion"]
        out["raisons"] = propre
    return out


def principal() -> int:
    if not os.environ.get("RECHERCHE_CLE"):
        print("RECHERCHE_CLE absente : service non démarré")
        return 1
    threading.Thread(target=plongeur, daemon=True).start()     # modèle de vecteurs chargé d'avance (mode question)
    ThreadingHTTPServer(("127.0.0.1", PORT), Gestion).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
