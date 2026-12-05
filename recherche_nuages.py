"""Nuages de mots de la page de recherche (2026-12-05, idée et décisions de l'auteur 17 h 55 - 17 h 58).

- À GAUCHE, 10 termes à noter, tirés chaque jour parmi les moins notés (noms des compartiments de la carte ; les
  mots-clés de la veille en sont retirés le 2026-12-05 à 18 h 12, la veille étant séparée de l'actualité). Un clic lance la recherche ; un terme est TRAITÉ quand au moins min(5, nombre de
  résultats) résultats sont notés pour lui, et il est aussitôt remplacé. Le tirage change chaque jour. Un terme sans
  aucun résultat n'est pas proposé (rien à noter).
- À DROITE, les mots de recherche des questions Metaculus du bot (registre/questions-acteurs.jsonl, « termes »),
  tels quels (en anglais, décision de l'auteur). Seulement les mots des QUESTIONS, jamais les prévisions de la foule ;
  rien ne va dans le bot. Un terme sans résultat est montré à part : c'est un trou de couverture.
Espace « veille » (2026-12-05, 18 h 27, demande de l'auteur) : le nuage de gauche change et propose les mots-clés de la
veille (ligne « Mots : » des articles), cherchés dans la veille ; les notes sont comptées par espace. Les notes données depuis un nuage sont marquées par leur origine (« nuage », « metaculus ») dans jugements.jsonl.
"""
from __future__ import annotations

import json
import random
import re
import sqlite3
from pathlib import Path

import recherche_index as ri

A_GAUCHE = 10
A_DROITE = 24
SEUIL = 5


def compter_notes(jugements: Path, espace: str = "actualite") -> dict[str, int]:
    """Requête (forme normée) → nombre de liens différents notés pour elle, dans cet espace (notes sans espace :
    actualité, seul espace avant le 2026-12-05 à 18 h 27)."""
    vus: dict[str, set] = {}
    if jugements.exists():
        for l in jugements.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("note") in (0, 1) and (d.get("espace") or "actualite") == espace:
                vus.setdefault(ri.norme(d.get("q") or ""), set()).add(d.get("lien"))
    return {q: len(v) for q, v in vus.items()}


def etat(c: sqlite3.Connection, terme: str, notes: dict[str, int], espace: str = "actualite") -> dict:
    n = len(ri.chercher(c, terme, 200, espace))
    k = notes.get(ri.norme(terme), 0)
    return {"terme": terme, "resultats": n, "notes": k, "traite": n > 0 and k >= min(SEUIL, n)}


def candidats_gauche(dossier: Path = Path("ecosystemes")) -> list[str]:
    import yaml
    out = []
    for f in sorted(dossier.glob("*.yaml")):
        try:
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("theme"):
            out += [ri._court(x.get("nom")) for x in d.get("compartiments") or [] if isinstance(x, dict)]
    vus, propres = set(), []
    for t in out:
        t = " ".join(str(t or "").split())
        if 3 <= len(t) <= 40 and ri.norme(t) and ri.norme(t) not in vus:
            vus.add(ri.norme(t))
            propres.append(t)
    return propres


def candidats_veille(veille: Path = Path("veille")) -> list[str]:
    vus, out = set(), []
    for x in ri.depuis_veille(veille):
        for m in (x.get("mots") or "").split(","):
            m = " ".join(m.split())
            if ":" in m:                           # marques internes du score de la veille (« malus : … »)
                continue
            if 3 <= len(m) <= 40 and ri.norme(m) and ri.norme(m) not in vus:
                vus.add(ri.norme(m))
                out.append(m)
    return out


def nuage_gauche(c: sqlite3.Connection, candidats: list[str], notes: dict[str, int], jour: str,
                 n: int = A_GAUCHE, espace: str = "actualite") -> list[dict]:
    """Ordre du jour : mélange tiré du jour (même ordre toute la journée), les moins notés d'abord ; on prend les n
    premiers termes non traités qui ont au moins un résultat."""
    ordre = candidats[:]
    random.Random(f"nuage-{espace}-{jour}").shuffle(ordre)
    ordre.sort(key=lambda t: notes.get(ri.norme(t), 0))          # tri stable : le mélange du jour départage
    out = []
    for t in ordre:
        e = etat(c, t, notes, espace)
        if e["resultats"] and not e["traite"]:
            out.append(e)
            if len(out) >= n:
                break
    return out


LIBELLES = {"election": "Élection", "conflit_escalade": "Conflit, escalade", "marche_prix": "Marché, prix",
            "technologie_ia": "Technologie, IA", "autorisation_reglementaire": "Autorisation, réglementation",
            "distinction_classement": "Distinction, classement", "sport": "Sport",
            "statistique_publiee": "Statistique publiée", "maintien": "Maintien", "procedure_legislative":
            "Procédure législative", "justice": "Justice", "accord_general": "Accord", "entreprise": "Entreprise",
            "rencontre": "Rencontre", "sante_epidemie": "Santé, épidémie", "action_executive": "Action exécutive",
            "climat_catastrophe": "Climat, catastrophe", "accord_conflit": "Accord de conflit",
            "jalon_projet": "Jalon de projet", "banque_centrale": "Banque centrale"}


def famille(titre: str) -> str:
    """Famille principale de la question (familles_situation, mots du titre, sans modèle) ; « Sans famille » sinon."""
    try:
        from familles_situation import familles
        f = familles(titre)
    except Exception:
        f = []
    return LIBELLES.get(f[0], f[0]) if f else "Sans famille"


def nuage_droite(c: sqlite3.Connection, registre: Path, notes: dict[str, int], n: int = A_DROITE) -> dict:
    """Étape A du 2026-12-05 (20 h 32 - 20 h 39, accord de l'auteur) : UN terme par question (le modèle en écrit 4 ou
    5 variantes) ; les questions dont aucun terme ne trouve de résultat passent « en off », rangées par famille.
    Rend {"termes": [un par question, le plus fourni non traité], "off": {famille: [{question, termes}]}}."""
    lignes = []
    if registre.exists():
        for l in registre.read_text(encoding="utf-8").splitlines():
            try:
                lignes.append(json.loads(l))
            except ValueError:
                pass
    termes, off, vus = [], {}, set()
    for q in sorted(lignes, key=lambda q: str(q.get("fin") or "9999")):      # échéance la plus proche d'abord
        titre = str(q.get("titre") or "")[:200]
        if titre in vus:
            continue
        vus.add(titre)
        variantes = []
        for t in q.get("termes") or []:
            t = " ".join(str(t).split())[:80]
            if t and ri.norme(t) not in {ri.norme(v["terme"]) for v in variantes}:
                variantes.append(etat(c, t, notes))
        if not variantes:
            continue
        fam = famille(titre)
        if not any(v["resultats"] for v in variantes):
            off.setdefault(fam, []).append({"question": titre, "url": q.get("url"),
                                            "termes": [v["terme"] for v in variantes]})
            continue
        restants = [v for v in variantes if v["resultats"] and not v["traite"]]
        if restants:
            meilleur = max(restants, key=lambda v: v["resultats"])
            termes.append({**meilleur, "question": titre, "url": q.get("url"), "famille": fam,
                           "variantes": len(variantes) - 1})
    return {"termes": termes[:n], "off": dict(sorted(off.items(), key=lambda kv: -len(kv[1])))}
