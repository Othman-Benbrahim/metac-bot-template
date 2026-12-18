"""Questions possibles : prévoir, à partir des possibles, les questions qui seront posées (proposition n°1 de l'auteur,
2026-12-13, 15 h 01 : « un algorithme que j'avais prévu pour la prévision des questions de métaculus, c'est à dire
prévoir algorithmiquement les questions posées à partir des possibles. Il faudrait étendre cette méthode, sans toucher
à métaculus, et pas forcément en passant par forecastbench. Applique celle ci déjà » ; 15 h 07 : « une page reliée à la
carte des écosystèmes ; relier mécaniquement des pistes de réponses via le moteur de recherche interne ou les puits de
données, sans toucher aux IA payantes ; comparer nos pistes aux questions réellement posées »).

Quatre mécanismes produisent les possibles du jour :
- calendrier : un moment daté dans les 30 jours (liste des questions probables) ;
- attention  : un sujet en forte hausse dans nos sources (liste des questions probables) ;
- seuil      : la série d'un compartiment de la carte fait un saut (|z| ≥ 2 sur la dernière période) ou touche son
               extrême de deux ans ;
- induction  : un lien vérifié A → B de la carte (micro-hypothèses) se déclenche : A vient de sauter, donc B devient
               une question probable dans le délai mesuré du lien.
Tournures : apprises sur les questions réellement posées (questions_externes.py), forme × sujet ; à défaut la forme la
plus fréquente du mécanisme. Pistes de réponse, toutes mécaniques et sans modèle : la série du compartiment (dernière
valeur, saut, extrême), ses autres puits de données, les sources du catalogue du bot qui en parlent, les articles du
moteur interne (nombre public ; titres privés, servis par /api/possibles).
Le seul appel de modèle : les mots-clés anglais d'un compartiment, une fois pour toutes (gardés dans
mots-compartiments.json), par le modèle LOCAL du serveur (modeles_locaux.py ; tout local depuis le 2026-12-13, 20 h 51).

Témoins scellés : chaque liste tire au hasard (graine = jour) autant de compartiments non signalés que de compartiments
signalés par seuil ou induction ; ils servent à la mesure préenregistrée (preenregistrements/questions-possibles.md).

Écrit registre/questions-possibles/<jour>.json (public : noms de compartiments, mots-clés, codes de séries, comptes ;
aucun titre d'article) et ~/alphabet/recherche/possibles-pistes.json (privé : titres et liens d'articles de l'index).
    uv run python questions_possibles.py           # liste du jour
    uv run python questions_possibles.py mesure    # mesure préenregistrée (quand les conditions sont réunies)
"""
from __future__ import annotations

import json
import random
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

DOSSIER = Path("registre") / "questions-possibles"
MOTS = DOSSIER / "mots-compartiments.json"
MESURE = Path("registre") / "questions-possibles-mesure.json"
PROBABLES = Path("registre") / "questions-probables"
Z_SAUT, ANS_EXTREME, N_DIFF_MIN = 2.0, 2, 24
FRAICHEUR = {"semaine": 21, "mois": 75}           # dernier point au plus vieux de… (jours)
HORIZON, SUIVI = 30, 14
MAXI_SEUIL = MAXI_INDUCTION = 40
LOT_MOTS, LOTS_PAR_NUIT = 25, 5        # modèle local sur 2 cœurs : ~2 min par lot (relecture du 13/12)

FORMES = [("election", r"\b(win|wins|won|elect\w*|election|primary|nominee|runoff|vote share|seats?)\b"),
          ("depart", r"\b(resign\w*|out as|step down|leave office|removed|fired|ousted|impeach\w*|successor|next)\b"),
          ("rencontre", r"\b(meet|meets|meeting|visit\w*|summit|talks?|call with)\b"),
          ("accord", r"\b(deal|agreement|ceasefire|cease-fire|treaty|truce|signs?|peace)\b"),
          ("decision", r"\b(cut|hike|raise|lower|ruling|rule|approve\w*|ban\w*|pass\w*|veto\w*|sanction\w*|tariffs?)\b"),
          ("seuil", r"\b(above|below|over|under|exceed\w*|at least|more than|less than|higher|lower|reach\w*|hit|record|"
                    r"\d[\d,.]*\s?(%|k|m|bn|b|million|billion|points?|\$)|\$\s?\d)"),
          ("compte", r"^how many\b|\bnumber of\b|\bhow much\b"),
          ("lieu_date", r"^when\b|^where\b|^which\b|^who\b")]
_FORMES = [(n, re.compile(p, re.I)) for n, p in FORMES]
GABARITS = {"election": "Qui l'emportera, ou le sortant gardera-t-il la main, sur « {nom} » ?",
            "depart": "Un responsable lié à « {nom} » quittera-t-il son poste d'ici le {fin} ?",
            "rencontre": "Une rencontre de haut niveau aura-t-elle lieu sur « {nom} » d'ici le {fin} ?",
            "accord": "Un accord (ou un cessez-le-feu) sera-t-il signé sur « {nom} » d'ici le {fin} ?",
            "decision": "La décision attendue sur « {nom} » ira-t-elle dans le sens d'un durcissement d'ici le {fin} ?",
            "seuil": "« {nom} » dépassera-t-il un seuil donné d'ici le {fin} ?",
            "compte": "Combien d'événements « {nom} » d'ici le {fin} ?",
            "lieu_date": "Quand, où ou qui, pour « {nom} », d'ici le {fin} ?",
            "evenement": "Un événement marquant sur « {nom} » d'ici le {fin} ?"}
FORME_DEFAUT = {"seuil": "seuil", "induction": "evenement", "calendrier": "evenement", "attention": "evenement"}
VIDES = {"with", "from", "that", "this", "will", "into", "over", "under", "about", "their", "there", "other", "world",
         "global", "market", "markets", "price", "prices", "rate", "rates", "index", "total", "news", "level", "state"}
VIDES_FR = {"dans", "pour", "avec", "entre", "leurs", "selon", "depuis", "ainsi", "autres", "toute", "toutes", "chaque",
            "comme", "mesure", "série", "séries", "données", "publiques", "public", "monde", "mondial", "mondiale"}


# ------------------------------------------------------------------ correspondance et formes
def forme(titre: str) -> str:
    for n, r in _FORMES:
        if r.search(titre or ""):
            return n
    return "evenement"


def _motif(mots: list[str]):
    m = [re.escape(x.strip()) for x in mots if x and (len(x.strip()) >= 3 or x.strip().isupper())
         and x.strip().lower() not in VIDES]
    return re.compile(r"\b(" + "|".join(m) + r")\b", re.I) if m else None


def correspond(titre: str, mots: list[str]) -> bool:
    """Un mot-clé du possible figure dans le titre, en mot entier (sans casse) ; mots de moins de 3 lettres seulement
    s'ils sont en capitales (sigles : EU, UN), mots vides écartés."""
    r = _motif(mots)
    return bool(r and r.search(titre or ""))


# ------------------------------------------------------------------ séries de la carte
def mouvement(serie: list[tuple[str, float]], auj: date) -> dict | None:
    """Saut de la dernière période (z sur les 104 dernières variations) et extrême de deux ans ; None si la série est
    trop courte ou trop vieille."""
    import calibrer as cb
    if len(serie) < N_DIFF_MIN + 2:
        return None
    pas = "semaine" if cb.pas_jours(serie) <= 10 else "mois"
    # relecture du 13/12 : la période en cours est incomplète (moyenne de 1 à 3 jours) et fabriquerait de faux sauts ;
    # on ne garde que les périodes closes
    debut_periode = auj - timedelta(days=auj.weekday()) if pas == "semaine" else auj.replace(day=1)
    closes = [(j, v) for j, v in serie if j[:10] < debut_periode.isoformat()]
    if not closes:
        return None
    dernier = max(j[:10] for j, _ in closes)
    if (auj - date.fromisoformat(dernier)).days > FRAICHEUR[pas]:
        return None
    g = cb.regrouper(closes, pas)
    v = np.array([g[k] for k in sorted(g)], dtype=float)
    if len(v) < N_DIFF_MIN + 2:
        return None
    d = np.diff(v)
    fen = 104 if pas == "semaine" else 36
    avant = d[-fen - 1:-1]
    sd = float(np.std(avant))
    z = 0.0 if sd == 0 else float((d[-1] - np.mean(avant)) / sd)
    n2 = 104 if pas == "semaine" else 24
    passe = v[-n2 - 1:-1]
    extreme = None
    if len(v) > n2:                                # au moins deux ans d'historique, sinon l'étiquette serait fausse
        extreme = "haut" if v[-1] > passe.max() else ("bas" if v[-1] < passe.min() else None)
    return {"pas": pas, "dernier": dernier, "valeur": round(float(v[-1]), 4), "z": round(z, 2), "extreme": extreme}


def signale(m: dict | None) -> bool:
    return bool(m) and (abs(m["z"]) >= Z_SAUT or m["extreme"] is not None)


def liens_verifies(relations: list[dict]) -> list[dict]:
    """Relations de la carte vérifiées par les micro-hypothèses ; délai lu dans la note (« retard N semaine(s) »)."""
    out = []
    for r in relations:
        if r.get("statut") != "verifie" or r.get("module") or r["de"] == r["vers"]:
            continue
        m = re.search(r"retard (\d+) (semaine|mois)", r.get("verification") or "")
        k, pas = (int(m.group(1)), m.group(2)) if m else (0, "semaine")
        jours = min(HORIZON, max(7, (k + 1) * (7 if pas == "semaine" else 30)))
        out.append({"de": r["de"], "vers": r["vers"], "retard": f"{k} {pas}(s)", "jours": jours})
    return out


# ------------------------------------------------------------------ mots-clés anglais des compartiments (modèle local, une fois)
def mots_compartiments(noeuds: dict, cache: dict, demander=None, compteur=None, sauver=None,
                       lots_max: int = LOTS_PAR_NUIT) -> dict:
    """Complète le cache des mots-clés anglais ; un appel par lot de 25 compartiments, modèle local seulement ;
    au plus `lots_max` lots par passage, cache enregistré après chaque lot (relecture du 13/12)."""
    manquants = [nid for nid in sorted(noeuds) if nid not in cache]
    if not manquants or demander is None:
        return cache
    for i in range(0, min(len(manquants), LOT_MOTS * lots_max), LOT_MOTS):
        lot = manquants[i:i + LOT_MOTS]
        desc = "\n".join(f"- {nid} : {noeuds[nid].get('nom', nid)} (thème {noeuds[nid].get('theme', '')} ; pays "
                         f"{','.join((noeuds[nid].get('geopolitique') or {}).get('pays') or []) or '—'})" for nid in lot)
        texte = ("Compartiments d'une carte des écosystèmes (noms en français). Pour chacun, donne 3 à 6 mots-clés ANGLAIS "
                 "tels qu'ils apparaîtraient dans le titre d'une question de prévision sur ce sujet (noms propres, pays, "
                 "institutions, termes précis ; pas de mots vagues comme market, price, world). Réponds en JSON : "
                 '{"identifiant": ["mot", "mot"]}\n' + desc)
        d = demander([{"role": "user", "content": texte}], compteur) or {}
        for nid in lot:
            v = d.get(nid)
            if isinstance(v, list):
                cache[nid] = [str(x)[:40] for x in v if str(x).strip()][:6]
        if sauver:
            sauver(cache)
    return cache


def demander_local(nom: str = "ecrivain"):
    """Relais de découverte restreint au modèle LOCAL du serveur (2026-12-13, 20 h 51 : tout local, sans Gemini ni
    aucun service extérieur). Le modèle doit tourner : `with modeles_locaux.Serveur(nom)`."""
    import decouverte_ia as dia
    import modeles_locaux as ml
    env = ml.env_local(nom)
    return (lambda messages, compteur: dia.demander(messages, compteur, env=env)), dia.Compteur()


# ------------------------------------------------------------------ puits de données
def _mots_fr(texte: str) -> set[str]:
    return {w for w in re.findall(r"[^\W\d_]{5,}", (texte or "").lower()) if w not in VIDES_FR}


def puits(noeud: dict, catalogue: dict) -> dict:
    """Pistes de données mécaniques : séries collectées du compartiment, puis sources du catalogue du bot dont la
    description partage au moins deux mots (5 lettres et plus) avec le compartiment."""
    traces = [{"source": t.get("source", "")[:120], "adaptateur": t["adaptateur"]}
              for t in noeud.get("traces") or [] if t.get("adaptateur") and t.get("statut") == "collecte"]
    mc = _mots_fr(" ".join([noeud.get("nom", "")] + list(noeud.get("elements") or [])))
    cat = sorted(nom for nom, c in catalogue.items() if len(mc & _mots_fr(c.get("pour", ""))) >= 2)
    return {"series": traces[:6], "catalogue": cat[:6]}


# ------------------------------------------------------------------ tournures apprises
def formes_apprises(mots: list[str], externes: list[dict], avant: str) -> list[tuple[str, int]]:
    from collections import Counter
    r = _motif(mots)
    if not r:
        return []
    return Counter(forme(q["titre"]) for q in externes if q.get("cree", "") < avant and r.search(q["titre"])).most_common(3)


def tournures(p: dict, externes: list[dict], auj: date) -> tuple[list[str], list[list]]:
    fin = p.get("jusquau") or (auj + timedelta(days=HORIZON)).isoformat()
    F = formes_apprises(p["mots"], externes, auj.isoformat())
    noms = [f for f, n in F if n >= 2][:2] or [FORME_DEFAUT.get(p["mecanisme"], "evenement")]
    return [GABARITS[f].format(nom=p["nom"], fin=fin) for f in noms], [list(x) for x in F]


# ------------------------------------------------------------------ construction
def depuis_probables(liste: dict) -> list[dict]:
    out = []
    for s in liste.get("sujets") or []:
        mec = "calendrier" if any(r.startswith("moment") for r in s.get("raisons", [])) else "attention"
        out.append({"id": s["id"], "mecanisme": mec, "nom": s["nom"], "mots": s.get("mots") or [],
                    "pourquoi": " ; ".join(s.get("raisons") or []), "jusquau": s.get("date") or "",
                    "compartiment": None, "famille": s.get("famille", ""), "tournures_probables": s.get("tournures") or [],
                    "source_resolution": s.get("source_resolution", "")})
    return out


# 2026-12-18 (angle mort de la carte vu par Manifold, « Fait le » de l'auteur) : 5ᵉ mécanisme, hors test A du
# préenregistrement questions-possibles (qui ne compte que seuil et induction) : les compartiments que les
# plateformes de questions touchent souvent ces 14 derniers jours (sport, IA, cinéma, marchés…), pour qu'un dossier
# existe avant les prochaines questions du même genre.
FREQ_JOURS, FREQ_MIN, MAXI_FREQUENCE = 14, 3, 80


def depuis_frequence(externes: list[dict], auj: date, noeuds: dict, mots: dict, termes=None) -> list[dict]:
    """Compartiments rattachés (listes de termes validées, mise_au_point/lecture_mecanique) par au moins FREQ_MIN
    questions des plateformes créées dans les FREQ_JOURS jours AVANT aujourd'hui ; mots = termes qui ont rattaché ces
    questions, plus les mots-clés du compartiment."""
    import questions_externes as qe
    if termes is None:
        from mise_au_point import lecture_mecanique as lm
        termes = [(t, lm._motif(t), rs) for t, rs in lm.routage(brut=True).items()]
    debut = (auj - timedelta(days=FREQ_JOURS)).isoformat()
    compte, vus = {}, {}
    for q in externes:
        if not (debut <= q.get("cree", "") < auj.isoformat()) or qe.bruit(q.get("titre", "")):
            continue
        touches = {}
        for t, m, rs in termes:
            if m.search(q["titre"]):
                for r in rs:
                    if r in noeuds:
                        touches.setdefault(r, set()).add(t)
        for r, ts in touches.items():
            compte[r] = compte.get(r, 0) + 1
            vus.setdefault(r, set()).update(ts)
    garde = sorted((r for r, n in compte.items() if n >= FREQ_MIN), key=lambda r: (-compte[r], r))[:MAXI_FREQUENCE]
    fin = (auj + timedelta(days=HORIZON)).isoformat()
    return [{"id": f"frequence:{r}", "mecanisme": "frequence", "nom": noeuds[r].get("nom", r),
             "mots": sorted(vus[r] | set(mots.get(r) or []))[:30],
             "pourquoi": f"{compte[r]} questions des plateformes en {FREQ_JOURS} jours", "jusquau": fin,
             "compartiment": r} for r in garde]


def _mvt(serie, auj):
    try:
        return mouvement(serie, auj)
    except Exception:                               # une série mal formée ne fait pas perdre la liste du jour
        return None


def episodes_vus(listes: dict[str, dict], avant: str) -> set[str]:
    return {p["episode"] for d, L in listes.items() if d < avant for p in L.get("possibles") or [] if p.get("episode")}


def construire(auj: date, noeuds: dict, relations: list[dict], series: dict, mots: dict, probables: dict,
               externes: list[dict], catalogue: dict, compter=None, vus: set[str] | None = None) -> dict:
    """series : {nid: (adaptateur, serie)} ; compter(mots) -> nombre d'articles de l'index en 17 jours (ou None) ;
    vus : épisodes déjà signalés dans les listes précédentes (un épisode = un compartiment et la date de son dernier
    point ; il n'est « nouveau » que le premier jour, relecture du 13/12)."""
    vus = vus or set()
    fin = (auj + timedelta(days=HORIZON)).isoformat()
    mvt = {nid: (a, _mvt(s, auj)) for nid, (a, s) in series.items()}
    P = depuis_probables(probables)
    seuils = []
    for nid, (a, m) in mvt.items():
        if signale(m) and mots.get(nid):
            raison = [f"saut z {m['z']:+g}"] if abs(m["z"]) >= Z_SAUT else []
            raison += [f"extrême de deux ans ({m['extreme']})"] if m["extreme"] else []
            ep = f"{nid}@{m['dernier']}"
            seuils.append({"id": f"seuil:{nid}", "mecanisme": "seuil", "nom": noeuds[nid].get("nom", nid), "mots": mots[nid],
                           "pourquoi": f"{a} : " + " ; ".join(raison), "jusquau": fin, "compartiment": nid,
                           "serie": {"adaptateur": a, **m}, "episode": ep, "nouveau": ep not in vus, "pas": m["pas"],
                           "force": abs(m["z"])})
    seuils.sort(key=lambda x: (not x["nouveau"], -x["force"]))
    induits = {}
    for L in liens_verifies(relations):
        a, m = mvt.get(L["de"], (None, None))
        if not signale(m) or L["vers"] not in noeuds or not mots.get(L["vers"]):
            continue
        p = induits.get(L["vers"])
        if p is None or abs(m["z"]) > p["force"]:
            ep = f"{L['vers']}<{L['de']}@{m['dernier']}"
            induits[L["vers"]] = {"id": f"induction:{L['de']}>{L['vers']}", "mecanisme": "induction",
                                  "nom": noeuds[L["vers"]].get("nom", L["vers"]), "mots": mots[L["vers"]],
                                  "pourquoi": f"lien vérifié depuis « {noeuds.get(L['de'], {}).get('nom', L['de'])} » "
                                              f"(retard {L['retard']}), qui vient de bouger ({a}, z {m['z']:+g})",
                                  "jusquau": (auj + timedelta(days=L["jours"])).isoformat(), "compartiment": L["vers"],
                                  "declencheur": L["de"], "episode": ep, "nouveau": ep not in vus, "pas": m["pas"],
                                  "force": abs(m["z"])}
    # tous les signalés, AVANT la coupe : aucun ne peut être tiré comme témoin
    signales_tous = {nid for nid, (_, m) in mvt.items() if signale(m)} | set(induits)
    induction = sorted(induits.values(), key=lambda x: (not x["nouveau"], -x["force"]))[:MAXI_INDUCTION]
    seuils = seuils[:MAXI_SEUIL]
    for p in seuils + induction:
        p.pop("force", None)
    try:
        frequents = depuis_frequence(externes, auj, noeuds, mots)
    except Exception as e:                          # le 5ᵉ mécanisme ne fait jamais perdre la liste du jour
        print(f"mécanisme fréquence non calculé ({type(e).__name__})")
        frequents = []
    tous = P + seuils + induction + frequents
    for p in tous:
        p["tournures"], p["formes_apprises"] = tournures(p, externes, auj)
        if p.get("tournures_probables") and not p["formes_apprises"]:
            p["tournures"] = p.pop("tournures_probables")
        p.pop("tournures_probables", None)
        if p.get("compartiment"):
            p["puits"] = puits(noeuds[p["compartiment"]], catalogue)
        p["articles_17j"] = compter(p["mots"]) if compter else None
    # témoins (relecture du 13/12) : séries récentes AU CALME, même pas (semaine, mois), autant que de nouveaux
    # épisodes signalés de ce pas ; tirage scellé, graine = jour
    rng = random.Random(auj.isoformat())
    temoins = []
    for pas in ("semaine", "mois"):
        n = len({p["compartiment"] for p in seuils + induction if p["nouveau"] and p["pas"] == pas})
        calmes = sorted(nid for nid, (_, m) in mvt.items()
                        if m and m["pas"] == pas and nid not in signales_tous and mots.get(nid))
        temoins += [{"compartiment": nid, "mots": mots[nid], "pas": pas} for nid in rng.sample(calmes, min(n, len(calmes)))]
    return {"date": auj.isoformat(), "calcule_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "preenregistrement": "preenregistrements/questions-possibles.md",
            "comptes": {"calendrier": sum(p["mecanisme"] == "calendrier" for p in tous),
                        "attention": sum(p["mecanisme"] == "attention" for p in tous),
                        "seuil": len(seuils), "induction": len(induction), "frequence": len(frequents),
                        "nouveaux_episodes": sum(p["nouveau"] for p in seuils + induction),
                        "series_suivies": len(series), "series_recentes": sum(m is not None for _, m in mvt.values()),
                        "liens_verifies": len(liens_verifies(relations)), "questions_externes_connues": len(externes)},
            "possibles": tous, "temoins": temoins}


def ecrire(liste: dict) -> tuple[Path, bool]:
    """(fichier, créé maintenant) ; jamais réécrite après son jour (préenregistrement)."""
    f = DOSSIER / f"{liste['date']}.json"
    if f.exists():
        return f, False
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return f, True


# ------------------------------------------------------------------ comparaison aux questions réellement posées
def rapprocher(listes: dict[str, dict], externes: list[dict], jours: int = SUIVI) -> list[dict]:
    """Pour chaque possible de chaque liste : les questions créées dans les `jours` suivants qui lui correspondent."""
    out = []
    for d, L in sorted(listes.items()):
        fin = (date.fromisoformat(d) + timedelta(days=jours)).isoformat()
        Q = [q for q in externes if d < q.get("cree", "") <= fin]
        for p in L.get("possibles") or []:
            r = _motif(p["mots"])
            vues = [q for q in Q if r and r.search(q["titre"])]
            out.append({"jour": d, "id": p["id"], "mecanisme": p["mecanisme"], "nom": p["nom"],
                        "compartiment": p.get("compartiment"), "questions": len(vues),
                        "exemples": [{"plateforme": q["plateforme"], "titre": q["titre"], "cree": q["cree"]} for q in vues[:3]]})
    return out


def bilan_comparaison(listes: dict[str, dict], externes: list[dict], auj: date) -> dict:
    """Affiché sur la page (descriptif, pas le verdict) : part des possibles suivis d'une vraie question, par mécanisme,
    sur les listes dont le suivi de 14 jours est complet ; et les témoins."""
    complets = {d: L for d, L in listes.items() if (date.fromisoformat(d) + timedelta(days=SUIVI)) <= auj}
    R = rapprocher(complets, externes)
    par = {}
    for r in R:
        x = par.setdefault(r["mecanisme"], [0, 0])
        x[0] += 1
        x[1] += r["questions"] > 0
    T = [0, 0]
    for d, L in complets.items():
        fin = (date.fromisoformat(d) + timedelta(days=SUIVI)).isoformat()
        Q = [q["titre"] for q in externes if d < q.get("cree", "") <= fin]
        for t in L.get("temoins") or []:
            T[0] += 1
            T[1] += any(correspond(q, t["mots"]) for q in Q)
    recents = rapprocher({d: L for d, L in listes.items() if d not in complets}, externes)
    return {"listes_completes": len(complets), "par_mecanisme": {k: {"possibles": n, "suivis": s} for k, (n, s) in par.items()},
            "temoins": {"possibles": T[0], "suivis": T[1]},
            "deja_vus": [r for r in recents if r["questions"]][:60]}


# ------------------------------------------------------------------ mesure préenregistrée
def mesurer(listes: dict[str, dict], externes: list[dict], auj: date, tirages: int = 2000) -> dict:
    """Test A du préenregistrement : NOUVEAUX épisodes signalés (seuil, induction) contre témoins scellés du même jour ;
    suivi de 14 jours ; rééchantillonnage par semaine de liste (les jours d'une même semaine ne sont pas indépendants)."""
    jours = sorted(d for d in listes if d >= "2026-12-14" and (date.fromisoformat(d) + timedelta(days=SUIVI)) <= auj)
    U = []                                          # (semaine, signalé ?, suivi ?)
    for d in jours:
        L = listes[d]
        fin = (date.fromisoformat(d) + timedelta(days=SUIVI)).isoformat()
        Q = [q["titre"] for q in externes if d < q.get("cree", "") <= fin]
        sem = date.fromisoformat(d).isocalendar()[:2]
        for p in L.get("possibles") or []:
            if p["mecanisme"] in ("seuil", "induction") and p.get("nouveau"):
                U.append((sem, 1, any(correspond(q, p["mots"]) for q in Q)))
        for t in L.get("temoins") or []:
            U.append((sem, 0, any(correspond(q, t["mots"]) for q in Q)))
    n_sig = sum(u[1] for u in U)
    if len(jours) < 21 or n_sig < 30 or n_sig == len(U):
        return {"pret": False, "listes_completes": len(jours), "episodes_signales": n_sig,
                "raison": "il faut au moins 21 listes au suivi complet et 30 nouveaux épisodes signalés, avec leurs témoins"}

    def ecart(G):
        s = [u for u in G if u[1]]
        t = [u for u in G if not u[1]]
        return None if not s or not t else sum(u[2] for u in s) / len(s) - sum(u[2] for u in t) / len(t)
    semaines = sorted({u[0] for u in U})
    par = {w: [u for u in U if u[0] == w] for w in semaines}
    rng = random.Random(20261213)
    b = []
    for _ in range(tirages):
        G = [u for _ in semaines for u in par[semaines[rng.randrange(len(semaines))]]]
        e = ecart(G)
        if e is not None:
            b.append(e)
    b.sort()
    e0 = ecart(U)
    bas, haut = b[int(0.025 * len(b))], b[int(0.975 * len(b)) - 1]
    sig = [u for u in U if u[1]]
    tem = [u for u in U if not u[1]]
    return {"pret": True, "listes_completes": len(jours), "semaines": len(semaines), "episodes_signales": len(sig),
            "temoins": len(tem), "part_signales": round(sum(u[2] for u in sig) / len(sig), 4),
            "part_temoins": round(sum(u[2] for u in tem) / len(tem), 4), "ecart": round(e0, 4),
            "intervalle_95": [round(bas, 4), round(haut, 4)], "tirages_valides": len(b),
            "reussite": e0 >= 0.05 and bas > 0}


# ------------------------------------------------------------------ passage du jour
def _listes() -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in DOSSIER.glob("20*.json")}


def principal(argv: list[str]) -> int:
    import questions_externes as qe
    auj = datetime.now(timezone.utc).date()
    externes = qe.lire()
    if argv[1:2] == ["mesure"]:
        r = mesurer(_listes(), externes, auj)
        if r.get("pret"):
            MESURE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False))
        return 0
    import adaptateurs as ad
    import alphabet_puits as ap
    import attention as at
    import calibrer as cb
    import ecosystemes as ec
    s = ec.assembler(ec.charger())
    noeuds = {n["id"]: n for n in s["noeuds"]}
    series = {}
    for nid, n in noeuds.items():
        a, serie = cb.premiere_serie(n, ad.REG)
        if a:
            series[nid] = (a, serie)
    cache = json.loads(MOTS.read_text(encoding="utf-8")) if MOTS.exists() else {}
    dem, cpt = demander_local()
    DOSSIER.mkdir(parents=True, exist_ok=True)

    def sauver(x):
        MOTS.write_text(json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    # mots-clés d'abord pour les compartiments à série et les cibles des liens vérifiés (les seuls signalés ou témoins) ;
    # le modèle local n'est lancé que s'il en manque
    utiles = set(series) | {L["vers"] for L in liens_verifies(s["relations"])}
    a_completer = {k: v for k, v in noeuds.items() if k in utiles}
    if any(k not in cache for k in a_completer):
        import modeles_locaux as ml
        try:
            with ml.Serveur("ecrivain"):
                cache = mots_compartiments(a_completer, cache, dem, cpt, sauver)
        except Exception as e:                       # sans modèle : la liste se fait avec les mots déjà connus
            print(f"modèle local indisponible ({type(e).__name__}) : mots-clés complétés plus tard")
    f = PROBABLES / f"{auj.isoformat()}.json"
    probables = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    catalogue = {**ap.CATALOGUE, **getattr(ap, "CATALOGUE_EXOTIQUES", {})}
    c, pistes = None, {}
    try:
        import recherche_index as ri
        c = ri.ouvrir()
    except Exception:
        pass
    depuis = (auj - timedelta(days=17)).isoformat()

    def compter(m):
        if c is None:
            return None
        A = at.dates_articles(c, m, depuis)
        pistes[" ".join(m)] = [{"date": x[0][:10], "titre": x[1], "lien": x[2]} for x in A[:5]]
        return len(A)
    listes = _listes()
    L = construire(auj, noeuds, s["relations"], series, cache, probables, externes, catalogue, compter,
                   episodes_vus(listes, auj.isoformat()))
    out, cree = ecrire(L)
    if c is not None and cree:                     # pistes privées seulement pour la liste qui vient d'être écrite
        import recherche_index as ri
        prive = {"date": auj.isoformat(), "pistes": {p["id"]: pistes.get(" ".join(p["mots"]), []) for p in L["possibles"]}}
        (ri.INDEX.parent / "possibles-pistes.json").write_text(json.dumps(prive, ensure_ascii=False), encoding="utf-8")
        # 2026-12-13, 16 h 40 (n°1 de l'auteur) : dossiers prêts, gardés 30 jours (fichier privé du serveur)
        import dossiers_possibles as dp
        dp.ecrire(dp.mettre_a_jour(dp.lire(), L, prive["pistes"], series, auj), auj)
    listes = _listes()
    B = bilan_comparaison(listes, externes, auj)
    (DOSSIER / "comparaison.json").write_text(json.dumps({"date": auj.isoformat(), **B}, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    print(json.dumps({"fichier": str(out), **L["comptes"], "appels_modele_local": cpt.appels,
                      "temoins": len(L["temoins"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
