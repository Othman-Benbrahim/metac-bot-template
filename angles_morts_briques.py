"""Rapport quotidien des angles morts des briques sur les questions ouvertes (2026-12-18, n° 1 ; décision de l'auteur :
« on passe au n°1 », 18/12, 18 h 45). Descriptif, sans modèle de langue, sans réseau ; diagnostic seulement (rien n'est
réglé sur ces questions).

Pour chaque question ouverte que le bot a prévue (journal-bot = oui/non, journal-autres = numérique, choix multiple,
date ; dernière prévision ; ni résolue ni échue) :
  - servie : une brique a donné la prévision (oui/non : bras B ; autres : fourchette, comptage, tranches) ;
  - écartée : une brique s'est proposée et le contradicteur l'a écartée (hors domaine) ;
  - ombre : une brique a calculé sans remplacer le bot (information publiée, consensus) ;
  - reconnue sans servir : le titre est reconnu par une brique codée (mêmes fonctions que tests/test_titres_pieges.py)
    mais rien n'a servi (données anciennes, horizon hors calibrage, échelle) : mécanisme en panne à regarder d'abord ;
  - non couverte : aucune brique ; rangée par type et par forme du titre, avec ses compartiments de la carte.
Le classement des formes non couvertes (nombre de questions ouvertes) dit où une brique manquerait le plus.

Sortie : registre/angles-morts-briques.json.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REG = Path("registre")
SORTIE = REG / "angles-morts-briques.json"

FORMES = [  # (forme, motif du titre) ; la première qui correspond l'emporte
    ("prix ou rendement", r"\b(price|prices|close|closing|settle\w*|returns?|stock|shares?|index|futures|bitcoin|btc|"
                          r"ethereum|eth|s&p|nasdaq|dow|brent|wti|gold|silver|yield|treasury)\b"),
    ("météo", r"\b(temperature|°[cf]|precipitation|rainfall|snow\w*|heat ?wave|hurricane|storm)\b"),
    ("élection, vote, sondage", r"\b(elections?|vote[sd]?|voting|ballots?|polls?|polling|seats?|primar(y|ies)|"
                                r"referend\w*|approval rating)\b"),
    ("sport", r"\b(nfl|nba|nhl|mlb|ufc|epl|premier league|champions league|world cup|super bowl|grand prix|f1|"
              r"tournament|match|game|season|playoffs?|championship|cup)\b"),
    ("publication ou annonce", r"\b(release[sd]?|announce\w*|publish\w*|report(s|ed)?|launch\w*|unveil\w*)\b"),
    ("accord, rencontre, diplomatie", r"\b(agreement|deal|treaty|ceasefire|truce|meet\w*|summit|talks|sanctions?)\b"),
    ("conflit, attaque", r"\b(war|attack\w*|strike[sd]?|missile\w*|invad\w*|killed|military|troops|drone\w*)\b"),
    ("dirigeant, mandat", r"\b(president|prime minister|resign\w*|impeach\w*|leader|ceo|minister|remain\w* in office)\b"),
    ("loi, justice, régulation", r"\b(law|bill|court|ruling|judge|ban\w*|regulat\w*|approve[sd]?|fda|sec)\b"),
    ("IA, technologie", r"\b(ai|openai|anthropic|gpt|llm|model|chatbot|benchmark|chip\w*|nvidia|apple|google)\b"),
    ("économie, indicateur", r"\b(gdp|inflation|cpi|unemployment|rate|fed|tariffs?|recession|jobs|payrolls)\b"),
]
FORMES = [(n, re.compile(m, re.I)) for n, m in FORMES]


# premier jour où la brique servait dans le bot (registre des décisions) : une question reconnue mais prévue avant ce
# jour n'est pas une panne, elle est « reconnue depuis la prévision » (une nouvelle prévision la ferait servir)
DEBUT = {"prix": "2026-11-15", "indicateur": "2026-11-21", "rougeole": "2026-11-21", "chiffre d'affaires": "2026-11-21",
         "rencontres": "2026-11-25", "série à une date": "2026-12-14", "taux": "2026-12-18", "comptage": "2026-12-18",
         "BPA": "2026-12-18"}   # briques oui/non : absentes de DEBUT, donc toujours « reconnue depuis la prévision »
# (dates de branchement non tenues ici) sauf prévision du jour des reconnaissances ou après
# dernière modification des reconnaissances (titres pièges) : avant, un titre aujourd'hui reconnu pouvait ne pas l'être
RECONNAISSANCE_DEPUIS = "2026-12-18"


def forme(titre: str, type_: str) -> str:
    t = titre or ""
    if type_ == "date" or re.match(r"^\s*when\b", t, re.I):
        return "date d'un événement"
    if re.match(r"^\s*how many\b", t, re.I):
        return "comptage"
    for n, rx in FORMES:
        if rx.search(t):
            return n
    return "autre"


def reconnue_binaire(t: str, jour: str, echeance: str) -> list[str]:
    """Briques oui/non dont estimer() rend une estimation pour ce titre (branchement et données compris)."""
    import functools
    import importlib
    import rencontres_regle as rr
    if not hasattr(rr.voyages, "cache_info"):     # COLT relu à chaque appel (5 s) : une seule lecture pour le rapport
        rr.voyages = functools.lru_cache(maxsize=1)(rr.voyages)
    j = dt.date.fromisoformat(jour) if jour else dt.date.today()
    appels = {"accords": lambda m: m.estimer(t, j), "annonces": lambda m: m.estimer(t),
              "banque_centrale": lambda m: m.estimer(t, j), "competitions": lambda m: m.estimer(t, 0.5),
              "elo": lambda m: m.estimer(t, j), "escalade": lambda m: m.estimer(t, 0.5),
              "evenements": lambda m: m.estimer(t, j.isoformat(), echeance, 0.5),
              "football_elo": lambda m: m.estimer(t, j), "justice": lambda m: m.estimer(t, j),
              "maintien": lambda m: m.estimer(t, j.isoformat(), echeance, 0.5, False), "produits": lambda m: m.estimer(t),
              "rencontres": lambda m: m.estimer(t, j), "scrutin": lambda m: m.estimer(t, j, echeance or None),
              "sommets": lambda m: m.estimer(t, j), "tennis_elo": lambda m: m.estimer(t, j)}
    out = []
    for nom, f in appels.items():
        try:
            if f(importlib.import_module(f"{nom}_regle")):
                out.append(nom)
        except Exception:
            continue
    return out


def reconnue(titre: str, type_: str, jour: str = "", echeance: str = "") -> list[str]:
    """Briques codées dont la reconnaissance accepte ce titre (fonctions de tests/test_titres_pieges.py)."""
    import bpa_regle as bpa
    import comptage_regle as cr
    import comptes_cumules as ccx
    import indicateurs_lents as ilx
    import rencontres_regle as rr
    import resultats_entreprises as rex
    import seuils_prix as sp
    import series_date as sdx
    import taux_fourchette as txf
    t = titre or ""
    out = []
    if type_ == "binaire":
        return reconnue_binaire(t, jour, echeance)
    for nom, ok in (("prix", lambda: sp.fourchette_eligible(t)), ("taux", lambda: txf.serie_du_titre(t)),
                    ("indicateur", lambda: ilx.serie_publication(t) or ilx._TOKYO.search(t)),
                    ("rougeole", lambda: ccx.est_total_rougeole(t)), ("série à une date", lambda: sdx.serie_du_titre(t)),
                    ("chiffre d'affaires", lambda: rex.entreprise(t)), ("BPA", lambda: bpa.est_bpa(t)),
                    ("comptage", lambda: cr.est_comptage(t) and not cr.exclue(t))):
        try:
            if ok():
                out.append(nom)
        except Exception:
            continue
    return out


def _jsonl(f: Path) -> list[dict]:
    if not f.exists():
        return []
    out = []
    for l in f.open(encoding="utf-8"):
        try:
            out.append(json.loads(l))
        except ValueError:
            continue
    return out


def _dict(x):
    if isinstance(x, dict):
        return x
    if isinstance(x, str) and x.startswith("{"):
        try:
            return ast.literal_eval(x)
        except (ValueError, SyntaxError):
            return {}
    return {}


def etat_brique(r: dict, type_: str) -> tuple[str, str | None]:
    """(état, brique) d'une prévision journalisée."""
    if type_ == "binaire":
        return ("servie", "oui/non") if r.get("bras_poste") == "B" else ("aucune", None)
    if r.get("brique_ecartee"):
        return "écartée", str(r["brique_ecartee"])
    fp = _dict(r.get("fourchette_prix"))
    if fp:
        return "servie", str(fp.get("actif"))
    c = _dict(r.get("comptage"))
    if c and c.get("valeurs") and not c.get("motif"):
        return "servie", "comptage"
    if any(k.endswith("_ombre") for k in r):
        return "ombre", next(k for k in r if k.endswith("_ombre"))
    return "aucune", None


def ouvertes(auj: str) -> list[dict]:
    resolues = {str(x.get("question_id")) for x in _jsonl(REG / "issues.jsonl") + _jsonl(REG / "issues-autres.jsonl")}
    der: dict[str, dict] = {}
    for f, type_def in ((REG / "journal-bot.jsonl", "binaire"), (REG / "journal-autres.jsonl", None)):
        for r in _jsonl(f):
            i = str(r.get("question_id"))
            if (str(r.get("publie", True)) == "False" or r.get("mode") == "test_questions" or i in resolues
                    or str(r.get("resolution_prevue") or "9999")[:10] < auj):
                continue
            r = {**r, "_type": type_def or str(r.get("type") or "?")}
            if i not in der or str(r.get("date_information", "")) >= str(der[i].get("date_information", "")):
                der[i] = r
    return list(der.values())


def construire(auj: str) -> dict:
    import dossier_interne as di
    qs = ouvertes(auj)
    etats = Counter()
    pannes, depuis, non_couvertes = [], [], defaultdict(list)
    for r in qs:
        t, ty = r.get("titre", ""), r["_type"]
        e, b = etat_brique(r, ty)
        rec = reconnue(t, ty, str(r.get("date_information") or "")[:10], str(r.get("resolution_prevue") or "")[:10])
        if e == "aucune" and rec:
            jour = str(r.get("date_information") or "")[:10]
            ligne = {"question_id": str(r.get("question_id")), "titre": t, "type": ty, "briques": rec,
                     "prevue_le": jour, "version_bot": r.get("version_bot"), "url": r.get("url")}
            if jour >= RECONNAISSANCE_DEPUIS and all(jour >= DEBUT.get(b, RECONNAISSANCE_DEPUIS) for b in rec):
                e = "reconnue sans servir"
                pannes.append(ligne)
            else:
                e = "reconnue depuis la prévision"
                depuis.append(ligne)
        elif e == "aucune":
            try:
                comps = sorted(di.rattachement(t)[0])
            except Exception:
                comps = []
            non_couvertes[(ty, forme(t, ty))].append({"titre": t, "compartiments": comps[:3]})
        etats[e] += 1
    classement = []
    for (ty, fo), l in sorted(non_couvertes.items(), key=lambda x: -len(x[1])):
        cp = Counter(c for q in l for c in q["compartiments"])
        classement.append({"type": ty, "forme": fo, "questions": len(l), "compartiments": dict(cp.most_common(3)),
                           "exemples": [q["titre"] for q in l[:3]]})
    return {"genere_le": auj, "questions_ouvertes": len(qs), "etats": dict(etats),
            "reconnues_sans_servir": pannes, "reconnues_depuis_la_prevision": depuis, "non_couvertes": classement,
            "lecture": "« reconnue sans servir » d'abord (mécanisme en panne) ; « reconnue depuis la prévision » : brique "
                       "ou correction postérieure à la prévision (une nouvelle prévision la ferait servir) ; puis les formes non couvertes les plus "
                       "nombreuses (brique manquante). Diagnostic seulement : rien n'est réglé sur ces questions."}


def principal() -> int:
    auj = dt.date.today().isoformat()
    r = construire(auj)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"angles morts : {r['questions_ouvertes']} questions ouvertes ; {r['etats']}")
    for p in r["reconnues_sans_servir"][:10]:
        print(f"  panne ? {p['briques']} : {p['titre'][:100]}")
    print(f"  reconnues depuis la prévision : {len(r['reconnues_depuis_la_prevision'])}")
    for c in r["non_couvertes"][:8]:
        print(f"  {c['questions']:3d}  {c['type']:<15} {c['forme']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
