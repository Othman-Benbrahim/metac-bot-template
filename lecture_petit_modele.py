"""Lecture du seuil et de l'échéance : la mécanique propose, un petit modèle choisit
(preenregistrements/lecture-mecanique-distillation.md, 2026-12-02).

Candidats : `lecture_regles` (chaque nombre avec sa valeur ; chaque échéance possible déjà convertie).
Choix : régression logistique sur n-grammes de la fenêtre du candidat et marques mécaniques. Aucun modèle de langue.

    python lecture_petit_modele.py entrainer     # écrit registre/lecture-petit-modele.pkl (+ seuils d'abstention)
"""
from __future__ import annotations

import json
import pickle
import re
from datetime import date, timedelta
from pathlib import Path

import lecture_regles as lr

MODELE = Path("registre/lecture-petit-modele.pkl")
EXACTITUDE_CIBLE = 0.96          # seuil d'abstention : le plus bas qui garde 96 % d'exactitude en validation croisée
UNITES = {"pourcentage", "monnaie", "points_de_base", "nombre"}
SENS = {"au-dessus", "au-dessous", "egal_ou_intervalle"}


# --------------------------------------------------------------------------- candidats
def _pretraiter(t: str) -> str:
    t = re.sub(r"\b(at least|more than|fewer than|less than|over|under|exactly)\s+(one|two|three|four|five|six|seven|"
               r"eight|nine|ten)\b", lambda m: f"{m.group(1)} {lr.MOTS_NOMBRES[m.group(2).lower()]}", t,
               flags=re.I)
    return re.sub(r"\bmore than (one )?half\b", "more than 50%", t, flags=re.I)


class _Faux:
    """Correspondance de forme minimale pour les candidats écrits en mots (« three months », « halved »)."""
    def __init__(self, m):
        self._m = m

    def start(self):
        return self._m.start()

    def end(self):
        return self._m.end()

    def group(self, k=0):
        return None if k in ("avant", "apres", "ech") else self._m.group(0)


def candidats_seuil(q: dict) -> list[dict]:
    """Chaque nombre du titre (sinon des critères) qui n'est ni une année ni une date, avec sa valeur."""
    out = []
    for source, t in (("titre", q.get("question") or ""), ("criteres", (q.get("resolution_criteria") or "")[:800])):
        t = _pretraiter(t)
        for m in lr.R_NOMBRE.finditer(t):
            if lr._est_annee_ou_date(t, m) or lr._regle_resolution(t, m):
                continue
            v = lr._valeur(m)
            if v is None:
                continue
            plage = re.match(r"^\s*(?:-|–|to)\s*[$€£¥]?\d+(?:\.\d+)?\s*(k|m|mn|b|bn|t|tn|thousand|millions?|billions?|"
                             r"trillions?)\b", t[m.end():m.end() + 24], re.I)
            if plage and not m.group("ech"):
                v *= lr.ECHELLE.get(plage.group(1).lower(), 1)
            out.append({"source": source, "t": t, "m": m, "valeur": v})
        tl = t.lower()
        for m in re.finditer(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b(?=\s+(or more\s+)?(consecutive\s+)?"
                             r"(trading days?|days?|weeks?|months?|years?|quarters?|times|countries|cities|states))", tl):
            out.append({"source": source, "t": t, "m": _Faux(m), "valeur": float(lr.MOTS_NOMBRES[m.group(1)]),
                        "genre": "mot"})
        for m in re.finditer(r"\b(halved|half|double[ds]?|doubling|triple[ds]?)\b", tl):
            v = {"h": 50.0, "d": 2.0, "t": 3.0}[m.group(1)[0]]
            out.append({"source": source, "t": t, "m": _Faux(m), "valeur": v, "genre": "mot"})
        for c in list(out):                           # échelles physiques : « 20 gigatons » → aussi 2e10
            if c.get("genre") is None and re.match(r"^\s*(gigatons?|gt|billion tons?)\b", tl[c["m"].end():c["m"].end() + 14]):
                out.append({**c, "valeur": c["valeur"] * 1e9, "genre": "echelle"})
        if out and source == "titre":
            break
    for i, c in enumerate(out):
        c["rang"], c["n"] = i, len(out)
    regle = lr.lire_seuil(q).get("seuil")
    for c in out:
        c["regle"] = regle is not None and _juste_seuil(c["valeur"], regle)
    if AUCUN["active"] and out:
        out.append({"aucun": True, "t": q.get("question") or "", "n": len(out), "regle_vide": regle is None})
    return out


def candidats_date(q: dict) -> list[dict]:
    out = []
    crit = lr._texte(q, "market_info_resolution_criteria", "resolution_criteria")
    for source, t, strict in (("criteres", crit, True), ("titre", (q.get("question") or "").strip(), False)):
        for pos, d in (lr._echeance_marquee(t, strict=strict, tous=True) or []):
            out.append({"source": source, "t": t, "pos": pos, "date": d, "genre": "marque"})
    for source, t in (("criteres", crit), ("titre", (q.get("question") or "").strip())):
        if not t:
            continue
        for d, pos, _ in lr._dates_explicites(t):
            out.append({"source": source, "t": t, "pos": pos, "date": d, "genre": "date"})
            out.append({"source": source, "t": t, "pos": pos, "date": d - timedelta(days=1), "genre": "veille"})
        for m in re.finditer(r"\b(\d{1,2})\s+(" + lr.NOM_MOIS + r"),?\s+(2[0-9]\d\d)\b", t, re.I):
            mo = lr.MOIS.get(m[2].lower()) or lr.MOIS_FR.get(m[2].lower())
            try:
                out.append({"source": source, "t": t, "pos": m.start(), "date": date(int(m[3]), mo, int(m[1])), "genre": "date"})
            except (TypeError, ValueError):
                pass
        for m in re.finditer(rf"\b({lr.NOM_MOIS})\.?,?\s+(?:of\s+)?(2[0-9]\d\d)\b", t, re.I):
            mo = lr.MOIS.get(m[1].lower()) or lr.MOIS_FR.get(m[1].lower())
            if mo:
                a_ = int(m[2])
                out.append({"source": source, "t": t, "pos": m.start(), "date": lr._fin_mois(a_, mo), "genre": "mois"})
                out.append({"source": source, "t": t, "pos": m.start(), "date": lr._fin_mois(a_, mo - 1) if mo > 1
                            else date(a_ - 1, 12, 31), "genre": "mois_avant"})
                out.append({"source": source, "t": t, "pos": m.start(), "date": date(a_, mo, 1), "genre": "mois_debut"})
        for m in re.finditer(r"(?<![\d.])(2[0-9]\d\d)(?![\d.])", t):
            a_ = int(m[1])
            if not 2000 <= a_ <= 2999:
                continue
            for d, g in ((date(a_, 12, 31), "fin_annee"), (date(a_ - 1, 12, 31), "fin_annee_avant"),
                         (date(a_, 6, 30), "mi_annee"), (date(a_, 1, 1), "debut_annee")):
                out.append({"source": source, "t": t, "pos": m.start(), "date": d, "genre": g})
    if V3["active"]:                                # v3 : « by June 30 » sans année → année courante et suivante
        annees = [int(a_) for a_ in re.findall(r"(?<![\d.])(20[2-9]\d)(?![\d.])", (q.get("question") or "") + " " + crit)]
        if not annees and q.get("jeu"):
            annees = [int(str(q["jeu"])[:4])]
        if annees:
            an = max(annees)
            for source, t in (("criteres", crit), ("titre", (q.get("question") or "").strip())):
                if not t:
                    continue
                for m in re.finditer(rf"\b({lr.NOM_MOIS})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?!,?\s*\d{{4}})", t, re.I):
                    mo = lr.MOIS.get(m[1].lower()) or lr.MOIS_FR.get(m[1].lower())
                    for a_ in (an, an + 1):
                        try:
                            out.append({"source": source, "t": t, "pos": m.start(), "date": date(a_, mo, int(m[2])),
                                        "genre": "sans_annee" if a_ == an else "sans_annee_suivante"})
                        except (TypeError, ValueError):
                            pass
    vus, uniques = set(), []
    for c in out:                                   # une date par jour et par source, la première occurrence
        k = (c["source"], c["date"])
        if k not in vus:
            vus.add(k)
            uniques.append(c)
    for i, c in enumerate(uniques):
        c["rang"], c["n"] = i, len(uniques)
    regle = lr.date_limite(q)
    titre = (q.get("question") or "")
    annees_titre = {int(a) for a in re.findall(r"(?<!\d)(2[0-9]\d\d)(?!\d)", titre)}
    par_source = {}
    for c in uniques:
        par_source.setdefault(c["date"], set()).add(c["source"])
    for c in uniques:
        c["regle"] = regle is not None and abs((date.fromisoformat(regle) - c["date"]).days) <= 1
        c["deux_sources"] = len(par_source[c["date"]]) == 2
        c["annee_titre"] = c["date"].year in annees_titre
        c["annee_titre_plus1"] = (c["date"].year + 1) in annees_titre
    if V3["active"] and uniques:
        uniques.append({"aucun": True, "t": titre, "n": len(uniques), "regle_vide": regle is None, "regle": regle is None})
    return uniques


# --------------------------------------------------------------------------- syntaxe (version 2, 2026-12-02)
SYNTAXE = {"active": False}
_NLP, _CACHE = {}, {}
DUREES = {"day", "days", "week", "weeks", "month", "months", "year", "years", "quarter", "quarters", "session",
          "sessions", "time", "times", "hour", "hours"}
INTRO = {"if", "when", "unless", "given", "assuming", "should", "once", "after", "before", "until", "while", "provided"}


def _doc(t: str):
    if t not in _CACHE:
        if "nlp" not in _NLP:
            import spacy
            _NLP["nlp"] = spacy.load("en_core_web_sm")
        if len(_CACHE) > 5000:
            _CACHE.clear()
        _CACHE[t] = _NLP["nlp"](t[:3000])
    return _CACHE[t]


def traits_syntaxe(t: str, debut: int) -> list[str]:
    """Place du candidat dans l'arbre : relation, chemin vers la racine, subordonnée et son introducteur."""
    if not SYNTAXE["active"] or debut >= 3000:
        return []
    d = _doc(t)
    tok = next((k for k in d if k.idx <= debut < k.idx + max(1, len(k.text))), None)
    if tok is None:
        tok = next((k for k in d if k.idx >= debut), None)
    if tok is None:
        return ["syn_aucun"]
    anc = list(tok.ancestors)
    chemin = [a.dep_ for a in anc][:4]
    f = [f"syn_dep_{tok.dep_}", f"syn_tete_dep_{tok.head.dep_}", f"syn_prof_{min(len(anc), 6)}",
         "syn_chemin_" + "_".join(chemin[:3])]
    f += [f"syn_anc_{a}" for a in set(chemin)]
    sub = next((a for a in [tok] + anc if a.dep_ in ("advcl", "relcl", "ccomp", "acl", "csubj")), None)
    if sub is not None:
        intro = next((c.lower_ for c in sub.children if c.dep_ in ("mark", "advmod") and c.lower_ in INTRO), "aucun")
        f += [f"syn_sub_{sub.dep_}", f"syn_intro_{intro}"]
    else:
        f.append("syn_principale")
    tete_nom = tok.head if tok.dep_ in ("nummod", "quantmod", "compound") else tok
    if tete_nom.lower_ in DUREES or tok.head.lower_ in DUREES:
        f.append("syn_duree")
    racine = next((a for a in anc if a.dep_ == "ROOT"), None)
    if racine is not None and tok.head == racine or (tok.head.head == racine and tok.head.dep_ in ("prep", "pobj", "dobj", "attr", "npadvmod")):
        f.append("syn_proche_racine")
    if racine is not None:
        f.append(f"syn_racine_{racine.lemma_.lower()}")
    return f


# --------------------------------------------------------------------------- traits
def _mots(s: str) -> list[str]:
    return re.findall(r"[a-zà-ÿ]+|[$€£%<>≥≤+]|\d+", s.lower())


def traits_seuil(c: dict) -> str:
    if c.get("aucun"):
        mots = _mots(c["t"])
        f = ["AUCUN", f"AUCUN_n_{min(c['n'], 4)}", f"AUCUN_regle_vide_{c['regle_vide']}"]
        f += [f"Q_{w}" for w in mots] + [f"Q2_{a}_{b}" for a, b in zip(mots, mots[1:])]
        return " ".join(f)
    t, m = c["t"], c["m"]
    av, ap = _mots(t[:m.start()])[-8:], _mots(t[m.end():])[:6]
    tl = t.lower()
    f = [f"B_{w}" for w in av] + [f"A_{w}" for w in ap] + [f"B2_{a}_{b}" for a, b in zip(av, av[1:])]
    f += [f"src_{c['source']}", f"rang_{min(c['rang'], 3)}", f"dernier_{c['rang'] == c['n'] - 1}", f"n_{min(c['n'], 4)}"]
    f += [f"unite_{(m.group('apres') or '').lower() or 'aucune'}", f"monnaie_{bool(m.group('avant'))}",
          f"ech_{bool(m.group('ech'))}", f"plus_{'+' in t[m.start():m.end()]}", f"genre_{c.get('genre') or 'chiffre'}",
          f"regle_{c.get('regle')}"]
    cond = bool(re.search(r"\b(if|conditional|given|assuming|should)\b", tl[:m.start()]))
    ou = bool(re.search(r"\bor\b", tl[max(0, m.start() - 40):m.start()]))
    duree = bool(re.match(r"^\s*(consecutive\s+)?(trading days?|days?|weeks?|months?|years?|times|quarters?)",
                          tl[m.end():m.end() + 25]))
    f += [f"cond_{cond}", f"ou_{ou}", f"duree_{duree}"]
    f += traits_syntaxe(t, m.start())
    return " ".join(f)


def traits_date(c: dict) -> str:
    if c.get("aucun"):
        mots = _mots(c["t"])
        f = ["AUCUN", f"AUCUN_n_{min(c['n'], 6)}", f"AUCUN_regle_vide_{c['regle_vide']}"]
        f += [f"Q_{w}" for w in mots] + [f"Q2_{a}_{b}" for a, b in zip(mots, mots[1:])]
        return " ".join(f)
    t, pos = c["t"], c["pos"]
    av, ap = _mots(t[max(0, pos - 80):pos])[-8:], _mots(t[pos:pos + 60])[:6]
    tl = t.lower()
    debut = max(tl.rfind(".", 0, pos), tl.rfind("\n", 0, pos)) + 1
    phrase = tl[debut:pos]
    annul = bool(re.search(r"ambigu|annul|delay|postpon|negatively|does not|not be awarded", phrase))
    cond = bool(re.search(r"\b(if|conditional|given|assuming)\b", phrase))
    f = [f"B_{w}" for w in av] + [f"A_{w}" for w in ap] + [f"B2_{a}_{b}" for a, b in zip(av, av[1:])]
    f += [f"src_{c['source']}", f"rang_{min(c['rang'], 3)}", f"dernier_{c['rang'] == c['n'] - 1}", f"n_{min(c['n'], 4)}",
          f"regle_{c['regle']}", f"genre_{c.get('genre')}", f"deux_{c['deux_sources']}",
          f"an_titre_{c['annee_titre']}", f"an_titre_p1_{c['annee_titre_plus1']}",
          f"regle_genre_{c['regle']}_{c.get('genre')}", f"src_genre_{c['source']}_{c.get('genre')}", f"fin_annee_{(c['date'].month, c['date'].day) == (12, 31)}",
          f"premier_jour_{c['date'].day == 1}",
          f"annul_{annul}", f"cond_{cond}"]
    f += traits_syntaxe(t, pos)
    return " ".join(f)


# --------------------------------------------------------------------------- apprentissage
def _vectoriseur():
    from sklearn.feature_extraction.text import HashingVectorizer
    return HashingVectorizer(n_features=2 ** 16, token_pattern=r"\S+", lowercase=False, alternate_sign=False,
                             norm="l2")


def _lr():
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=2.0, max_iter=2000, class_weight="balanced")


def _juste_seuil(v, vrai) -> bool:
    try:
        return abs(float(v) - float(vrai)) <= 0.005 * max(abs(float(vrai)), 1e-9)
    except (TypeError, ValueError):
        return False


AUCUN = {"active": False}      # version 2 : candidat « pas de seuil », toujours en dernier
V3 = {"active": False}         # version 3 : dates sans année, « pas d'échéance », abstention selon l'accord avec la règle


def _choisir(scores: list[float], tau, aucun_dernier: bool = False, regles: list[bool] | None = None):
    """tau : un nombre, ou (tau_accord, tau_desaccord) en v3 selon que la règle figée choisit le même candidat."""
    if not scores:
        return None
    i = max(range(len(scores)), key=lambda k: scores[k])
    if aucun_dernier and i == len(scores) - 1:
        return None
    if isinstance(tau, (tuple, list)):
        t = tau[0] if (regles and regles[i]) else tau[1]
    else:
        t = tau
    return i if scores[i] >= t else None


def _tau(resultats) -> float | tuple:
    """resultats : (scores, justesse par candidat, la vérité a une valeur, « aucun » en dernier, accord règle par
    candidat). v1-v2 : un seuil. v3 : la paire (accord, désaccord) qui maximise la réponse à exactitude visée."""
    def mesure(tau):
        rendus = justes = rep = 0
        for sc, ok, av, ad, rg in resultats:
            i = _choisir(sc, tau, ad, rg)
            if i is None:
                continue
            rendus += 1
            justes += bool(av and ok[i])
            rep += bool(av)
        return (justes / rendus if rendus else 0.0), rep
    grille = [k / 100 for k in range(0, 100)]
    if not V3["active"]:
        for tau in grille:
            exa, _ = mesure(tau)
            if exa >= EXACTITUDE_CIBLE:
                return tau
        return 1.0
    meilleur, rep_max = (1.0, 1.0), -1
    for ta in grille[::2]:
        for td in grille[::2]:
            exa, rep = mesure((ta, td))
            if exa >= EXACTITUDE_CIBLE and rep > rep_max:
                meilleur, rep_max = (ta, td), rep
    return meilleur


def entrainer(exemples_seuil: list[dict], exemples_date: list[dict]) -> dict:
    """exemples_seuil : {q, seuil, sens, unite} ; exemples_date : {q, echeance}. Validation croisée 5 plis pour tau."""
    import numpy as np
    from sklearn.model_selection import KFold
    vec = _vectoriseur()
    out = {}
    for champ, exemples, gen, tr, juste in (
            ("seuil", exemples_seuil, candidats_seuil, traits_seuil, lambda c, e: _juste_seuil(c["valeur"], e["seuil"])),
            ("date", exemples_date, candidats_date, traits_date,
             lambda c, e: e["echeance"] is not None and abs((c["date"] - date.fromisoformat(e["echeance"])).days) <= 1)):
        cands = [gen(e["q"]) for e in exemples]
        cle = "seuil" if champ == "seuil" else "echeance"
        oks = [[(e.get(cle) is None) if c.get("aucun") else (e.get(cle) is not None and bool(juste(c, e)))
                for c in cs] for cs, e in zip(cands, exemples)]
        a_val = [e.get("seuil" if champ == "seuil" else "echeance") is not None for e in exemples]
        resultats = []
        for app, val in KFold(5, shuffle=True, random_state=20261202).split(exemples):
            X = [tr(c) for i in app for c in cands[i]]
            y = [ok for i in app for ok in oks[i]]
            if len(set(y)) < 2:
                continue
            m = _lr().fit(vec.transform(X), y)
            for i in val:
                sc = list(m.predict_proba(vec.transform([tr(c) for c in cands[i]]))[:, 1]) if cands[i] else []
                resultats.append((sc, oks[i], a_val[i], bool(cands[i] and cands[i][-1].get("aucun")),
                                  [bool(c.get("regle")) for c in cands[i]]))
        tau = _tau(resultats)
        def _vc(t):
            r = j = 0
            for sc, ok, av, ad, rg in resultats:
                i = _choisir(sc, t, ad, rg)
                if i is not None:
                    r += 1; j += bool(av and ok[i])
            n = sum(r[2] for r in resultats)
            return {"exactitude": round(j / r, 4) if r else None, "reponse": round(sum(
                1 for sc, ok, av, ad, rg in resultats if av and _choisir(sc, t, ad, rg) is not None) / n, 4) if n else None}
        vc = {"au_tau": _vc(tau), "sans_abstention": _vc(0.0)}
        if isinstance(tau, tuple):
            tau = list(tau)
        m = _lr().fit(vec.transform([tr(c) for cs in cands for c in cs]), [o for os in oks for o in os])
        out[champ] = {"modele": m, "tau": tau, "n_exemples": len(exemples), "validation_croisee": vc,
                      "couverture_candidats": round(sum(any(o) for o in oks) / max(1, sum(a_val)), 4)}
    # sens et unité : sur le candidat juste de chaque exemple de seuil
    Xs, ys, yu = [], [], []
    for e in exemples_seuil:
        for c in candidats_seuil(e["q"]):
            if not c.get("aucun") and e.get("seuil") is not None and _juste_seuil(c["valeur"], e["seuil"]):
                Xs.append(traits_seuil(c)); ys.append(e.get("sens") or "aucun"); yu.append(e.get("unite") or "aucune")
                break
    out["sens"] = {"modele": _lr().fit(vec.transform(Xs), ys)}
    out["unite"] = {"modele": _lr().fit(vec.transform(Xs), yu)}
    out["syntaxe"] = SYNTAXE["active"]
    out["aucun"] = AUCUN["active"]
    out["v3"] = V3["active"]
    return out


def lire(q: dict, modele: dict) -> dict:
    SYNTAXE["active"] = bool(modele.get("syntaxe"))
    AUCUN["active"] = bool(modele.get("aucun"))
    V3["active"] = bool(modele.get("v3"))
    vec = _vectoriseur()
    res = {}
    cs = candidats_seuil(q)
    if cs:
        sc = list(modele["seuil"]["modele"].predict_proba(vec.transform([traits_seuil(c) for c in cs]))[:, 1])
        i = _choisir(sc, modele["seuil"]["tau"], bool(cs[-1].get("aucun")), [bool(c.get("regle")) for c in cs])
        if i is not None:
            x = vec.transform([traits_seuil(cs[i])])
            res["seuil"] = cs[i]["valeur"]
            s = modele["sens"]["modele"].predict(x)[0]
            u = modele["unite"]["modele"].predict(x)[0]
            if s in SENS:
                res["sens"] = s
            if u in UNITES:
                res["unite"] = u
    cd = candidats_date(q)
    if cd:
        sc = list(modele["date"]["modele"].predict_proba(vec.transform([traits_date(c) for c in cd]))[:, 1])
        i = _choisir(sc, modele["date"]["tau"], bool(cd[-1].get("aucun")), [bool(c.get("regle")) for c in cd])
        if i is not None:
            res["date_limite"] = cd[i]["date"].isoformat()
    return res


def sauver(modele: dict) -> None:
    MODELE.write_bytes(pickle.dumps(modele))


def charger() -> dict:
    return pickle.loads(MODELE.read_bytes())
