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
            if d.get("note") in (0, 1, -1) and (d.get("espace") or "actualite") == espace:   # -1 : « je ne sais pas »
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


VIDES = set("the a an of to in on at by for and or is are was be as with from after over new how why what who will its "
             "says said amid into his her their this that than more about up out not no le la les des du de un une et en "
             "pour sur dans au aux est par qui que avec il elle ils plus son sa ses leur après contre entre".split())


MOIS_JOURS = set("january february march april may june july august september october november december monday tuesday "
                 "wednesday thursday friday saturday sunday janvier février mars avril mai juin juillet août septembre "
                 "octobre novembre décembre lundi mardi mercredi jeudi vendredi samedi dimanche".split())


def candidats_titres(c: sqlite3.Connection, jours: int = 30, min_docs: int = 3, aujourdhui: str | None = None) -> list[str]:
    """Termes de l'actualité récente (2026-12-05, 21 h 51 : le nuage s'épuisait) : noms propres et suites de noms
    propres des titres (et de leur traduction) des `jours` derniers jours, présents dans au moins `min_docs` articles
    d'actualité. Sans modèle : majuscules et comptage. Un mot à majuscule n'est retenu que s'il apparaît aussi en
    MILIEU d'un titre écrit en casse normale (sinon c'est une majuscule de début de phrase, « Opinion », ou de titre
    tout en majuscules initiales, « Status: Authorised ») ; les possessifs sont
    ramenés au nom (« Russia's » → « Russia »). Les plus fréquents d'abord."""
    from collections import Counter
    from datetime import date, timedelta
    debut = (date.fromisoformat(aujourdhui) if aujourdhui else date.today()) - timedelta(days=jours)
    compte: Counter = Counter()
    milieu: Counter = Counter()
    forme: dict[str, str] = {}
    genres = ri.ESPACES["actualite"]                       # 2026-12-10 : puits compris
    for titre, fr in c.execute(f"SELECT titre, COALESCE(titre_fr, '') FROM docs WHERE genre IN ({','.join('?' * len(genres))}) "
                               "AND date >= ?", (*genres, debut.isoformat())):
        vus = set()
        for t in (titre, fr):
            longs = [w for w in (t or "").split() if len(w) > 3]
            casse_titre = bool(longs) and sum(w[:1].isupper() for w in longs) / len(longs) > 0.6   # « Status: Authorised »
            for m in re.finditer(r"\b(?:[A-ZÀ-Ý][\w'’-]+)(?:\s+(?:[A-ZÀ-Ý][\w'’-]+|of|de|du|des|la|le))*", t or ""):
                mots = [re.sub(r"['’]s$", "", w) for w in m.group(0).split()]
                mots = [w for w in mots if w.lower() not in VIDES and w.lower() not in MOIS_JOURS and not w.isdigit()]
                while mots and mots[-1].lower() in ("of", "de", "du", "des", "la", "le"):
                    mots.pop()
                if not mots:
                    continue
                terme = " ".join(mots)
                if len(terme) < 3 or (terme.isupper() and len(terme) <= 4):
                    continue
                n = ri.norme(terme)
                if not n:
                    continue
                avant = (t or "")[:m.start()].rstrip()[-1:]            # début de proposition : « Status: Opinion »
                if avant and avant not in ":;,(‘'\"«—–-|?!." and not casse_titre:
                    milieu[n] += 1
                if n not in vus:
                    vus.add(n)
                    compte[n] += 1
                    forme.setdefault(n, terme)
    return [forme[n] for n, k in compte.most_common() if k >= min_docs and milieu[n] >= 2]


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


def bilan(c: sqlite3.Connection, jugements: Path, min_notes: int = 3) -> dict:
    """Ce que disent les notes déjà données (2026-12-05, 21 h 51, demande de l'auteur) : descriptif seulement, visible
    sur sa page (clé), jamais publié. Une note compte une fois par (recherche, lien), la dernière l'emporte."""
    notes: dict[tuple[str, str], dict] = {}
    incertains: set[tuple[str, str]] = set()
    signaux: dict[tuple[str, str], bool] = {}
    if jugements.exists():
        for l in jugements.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            k = (ri.norme(d.get("q") or ""), d.get("lien"))
            if d.get("note") in (0, 1):
                notes[k] = d
                incertains.discard(k)
            elif d.get("note") == -1:
                incertains.add(k)
                notes.pop(k, None)
            elif d.get("signal"):
                signaux[(d.get("lien"), d["signal"])] = not d.get("annule")
    source = {}
    liens = {l for _, l in notes} | {l for l, _ in signaux}
    for lien in liens:
        r = c.execute("SELECT source FROM docs WHERE lien = ?", (lien,)).fetchone()
        source[lien] = (r[0] if r else "") or "(source inconnue)"
    from collections import Counter, defaultdict
    par_origine, par_espace = Counter(), Counter()
    par_source: dict[str, list[int]] = defaultdict(list)
    par_recherche: dict[str, list[int]] = defaultdict(list)
    for (q, lien), d in notes.items():
        par_origine[d.get("origine") or "libre"] += 1
        par_espace[d.get("espace") or "actualite"] += 1
        par_source[source.get(lien, "")].append(d["note"])
        par_recherche[d.get("q") or q].append(d["note"])
    sig = Counter(s for (l, s), actif in signaux.items() if actif)
    sig_source = Counter(source.get(l, "") for (l, s), actif in signaux.items() if actif and s == "bruit")

    def ligne(nom, v):
        return {"nom": nom, "notes": len(v), "oui": sum(v), "part_oui": round(sum(v) / len(v), 2)}
    sources = [ligne(k, v) for k, v in par_source.items() if len(v) >= min_notes]
    n = len(notes)
    mesurables = sum(1 for v in par_recherche.values() if 0 < sum(v) < len(v))   # au moins un oui ET un non
    return {"notes": n, "oui": sum(d["note"] for d in notes.values()), "incertains": len(incertains),
            "recherches_notees": len(par_recherche), "recherches_mesurables": mesurables,
            "par_origine": dict(par_origine),
            "par_espace": dict(par_espace), "signaux": dict(sig),
            "sources_utiles": sorted(sources, key=lambda x: (-x["part_oui"], -x["notes"]))[:8],
            "sources_decevantes": sorted(sources, key=lambda x: (x["part_oui"], -x["notes"]))[:8],
            "sources_bruit": [{"nom": k, "n": v} for k, v in sig_source.most_common(8)],
            "recherches_sans_oui": sorted([k for k, v in par_recherche.items() if len(v) >= min_notes and not sum(v)])[:20],
            "avertissement": "descriptif ; trop peu de notes pour conclure" if n < 200 else "descriptif"}
