"""Lettres d'information transformées en flux (2026-12-06, 12 h 00 et 13 h 12, accord de l'auteur).

Beaucoup de bonnes sources (sites officiels, bases de données) n'ont pas de flux RSS mais envoient une newsletter.
Comme Kill the Newsletter, mais chez nous :
1. Sur la page de recherche, « Créer une adresse de lettre » : le serveur fabrique une adresse unique
   (…@lettres.visiondufutur.com, domaine LETTRES_DOMAINE) ; l'auteur y inscrit la newsletter, à la main.
2. Le routage des courriels de Cloudflare (gratuit, sous-domaine) reçoit le courrier ; un petit programme Cloudflare
   (serveur/cloudflare/worker-lettres.js) l'envoie au serveur par le tunnel existant (POST /api/courriel), avec un mot
   de passe partagé fabriqué par le serveur (lettres-secret.txt, jamais dans le dépôt ni dans les sauvegardes). Aucun
   port de courrier ouvert sur le serveur.
3. De chaque courriel on garde le sujet, l'expéditeur (domaine), la date et les liens avec leur texte ; le corps est
   jeté, les images jamais chargées (règle : jamais le texte des articles). Les liens dont le texte ressemble à un titre
   entrent dans l'index (genre « flux », source = nom de la lettre) au passage suivant de recherche_index.
4. La page montre le dernier courriel de chaque adresse (pour cliquer le lien de confirmation d'abonnement).
Fichiers privés (dossier de l'index) : lettres.json, lettres-courriels.jsonl, lettres-secret.txt.
"""
from __future__ import annotations

import email
import email.policy
import hmac
import json
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from email.utils import parseaddr, parsedate_to_datetime
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

import recherche_index as ri

DOSSIER = ri.INDEX.parent
ADRESSES = DOSSIER / "lettres.json"
COURRIELS = DOSSIER / "lettres-courriels.jsonl"
SECRET = DOSSIER / "lettres-secret.txt"
DOMAINE = os.environ.get("LETTRES_DOMAINE", "lettres.visiondufutur.com")
TAILLE_MAX = 3_000_000
MAX_LIENS = 60
TITRE_MIN = 25                    # un texte de lien plus court n'est pas un titre (« Lire la suite », « ici »)
BRUIT = re.compile(r"unsubscribe|désabonn|desabonn|désinscri|preferences|préférences|privacy|confidentialit|"
                   r"view (it )?in (your )?browser|voir (la version )?en ligne|version web|web version|mailto:|"
                   r"facebook\.com|twitter\.com|x\.com/|linkedin\.com|instagram\.com|youtube\.com|tiktok\.com|"
                   r"manage (your )?subscription|update your|forward to a friend|transférer", re.I)
_verrou = threading.Lock()


def _lire(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def _maintenant() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def secret(creer: bool = True) -> str:
    """Mot de passe partagé avec le programme Cloudflare ; fabriqué une fois, gardé sur le serveur seulement."""
    try:
        s = SECRET.read_text(encoding="utf-8").strip()
        if s:
            return s
    except OSError:
        pass
    if not creer:
        return ""
    s = secrets.token_urlsafe(32)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    SECRET.write_text(s, encoding="utf-8")
    try:
        os.chmod(SECRET, 0o600)
    except OSError:
        pass
    return s


def secret_ok(donne: str | None) -> bool:
    s, donne = secret(creer=False), str(donne or "").strip()     # espaces et retours à la ligne du copier-coller
    return bool(s and donne) and hmac.compare_digest(s.encode(), donne.encode())


def creer(nom: str, categorie: str = "", site: str = "") -> dict:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:80] or "lettre"
    with _verrou:
        liste = _lire(ADRESSES, [])
        while True:
            local = secrets.token_hex(4)
            if not any(x["local"] == local for x in liste):
                break
        x = {"local": local, "adresse": f"{local}@{DOMAINE}", "nom": nom, "categorie": str(categorie or "")[:120],
             "site": str(site or "")[:200], "cree_le": _maintenant(), "actif": True}
        liste.append(x)
        DOSSIER.mkdir(parents=True, exist_ok=True)
        ADRESSES.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return x


def supprimer(local: str) -> bool:
    with _verrou:
        liste = _lire(ADRESSES, [])
        x = next((x for x in liste if x["local"] == local), None)
        if not x:
            return False
        x["actif"], x["supprime_le"] = False, _maintenant()
        ADRESSES.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def _courriels() -> list[dict]:
    out = []
    try:
        for l in COURRIELS.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                continue
    except OSError:
        pass
    return out


def lister() -> list[dict]:
    """Adresses actives, avec le nombre de courriels reçus et le dernier (sujet, date, liens pour confirmer)."""
    par: dict[str, list[dict]] = {}
    for m in _courriels():
        par.setdefault(m.get("local", ""), []).append(m)
    out = []
    for x in _lire(ADRESSES, []):
        if not x.get("actif"):
            continue
        recus = par.get(x["local"], [])
        dernier = recus[-1] if recus else None
        out.append({**x, "recus": len(recus), "dernier": dernier and {
            "recu_le": dernier["recu_le"], "sujet": dernier["sujet"], "expediteur": dernier["expediteur"],
            "liens": dernier["liens"][:8]}})
    return out


def _liens_html(html: str) -> list[tuple[str, str]]:
    out = []
    for m in re.finditer(r"<a\b[^>]*?href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", html, re.I | re.S):
        texte = re.sub(r"<[^>]+>", " ", m.group(2))
        out.append((unescape(m.group(1)).strip(), re.sub(r"\s+", " ", unescape(texte)).strip()))
    return out


def lire_courriel(brut: bytes) -> dict:
    """Sujet, expéditeur (domaine), date et liens (adresse, texte) d'un courriel brut ; le corps n'est pas gardé."""
    m = email.message_from_bytes(brut, policy=email.policy.default)
    sujet = re.sub(r"\s+", " ", str(m.get("subject") or "")).strip()[:300]
    exp = parseaddr(str(m.get("from") or ""))[1].lower()
    try:
        date = parsedate_to_datetime(str(m.get("date"))).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        date = _maintenant()
    paires: list[tuple[str, str]] = []
    for part in m.walk():
        ct = part.get_content_type()
        if ct not in ("text/html", "text/plain") or part.is_attachment():
            continue
        try:
            contenu = part.get_content()
        except Exception:
            continue
        if ct == "text/html":
            paires += _liens_html(contenu)
        elif not paires:
            paires += [(u, "") for u in re.findall(r"https?://[^\s<>\"')\]]+", contenu)]
    liens, vus = [], set()
    for u, t in paires:
        if not u.startswith(("http://", "https://")) or u in vus or re.search(r"\.(png|jpe?g|gif|webp)(\?|$)", u, re.I):
            continue
        vus.add(u)
        liens.append({"url": u[:600], "texte": t[:200], "bruit": bool(BRUIT.search(u + " " + t))})
        if len(liens) >= MAX_LIENS:
            break
    return {"sujet": sujet, "expediteur": exp.split("@")[-1] if "@" in exp else exp, "date": date, "liens": liens}


def recevoir(destinataire: str, brut: bytes) -> tuple[int, str]:
    """Courriel transmis par Cloudflare → (code HTTP, message). Adresse inconnue ou supprimée : refus (404)."""
    if len(brut) > TAILLE_MAX:
        return 413, "courriel trop gros"
    local = str(destinataire or "").strip().lower().split("@")[0]
    x = next((x for x in _lire(ADRESSES, []) if x["local"] == local and x.get("actif")), None)
    if not x:
        return 404, "adresse inconnue"
    try:
        lu = lire_courriel(brut)
    except Exception:
        return 400, "courriel illisible"
    ligne = {"local": local, "nom": x["nom"], "recu_le": _maintenant(), **lu}
    with _verrou, COURRIELS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return 200, "reçu"


def documents() -> list[dict]:
    """Pour l'index : chaque lien dont le texte ressemble à un titre, et le sujet de chaque courriel."""
    out = []
    for m in _courriels():
        jour = (m.get("date") or m.get("recu_le") or "")[:16]
        source = f"Lettre : {m.get('nom') or m.get('expediteur')}"
        principaux = [l for l in m.get("liens") or [] if not l.get("bruit")]
        pris = set()
        for l in principaux:
            t = l.get("texte") or ""
            if len(t) >= TITRE_MIN and len(t.split()) >= 4:
                pris.add(l["url"])
                out.append({"lien": l["url"], "titre": t, "date": jour, "source": source, "genre": "flux",
                            "themes": "Lettre d'information"})
        reste = [l for l in principaux if l["url"] not in pris]    # le sujet, sur un lien qui n'est pas déjà un titre
        if reste and m.get("sujet"):
            out.append({"lien": reste[0]["url"], "titre": m["sujet"], "date": jour, "source": source,
                        "genre": "flux", "themes": "Lettre d'information"})
    vus, propres = set(), []
    for d in out:
        if d["lien"] not in vus:
            vus.add(d["lien"])
            propres.append(d)
    return propres


def domaine_de(url: str) -> str:
    d = urlparse(url if "://" in url else "https://" + url).netloc.lower()
    return d[4:] if d.startswith("www.") else d
