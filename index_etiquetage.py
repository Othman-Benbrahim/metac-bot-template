"""Étiquetage des titres de l'index (étape 2 de la feuille de route de l'auteur, 2026-12-02, 19 h 40).

Chaque titre gardé par l'index (version 2) reçoit : ses compartiments (termes du lexique de lecteur-local reconnus dans
le titre) et sa famille de situation (`familles_situation.familles`, la même grille que les questions du bot).
Chaque source reçoit un profil : nombre de titres, familles et compartiments couverts.

    python index_etiquetage.py etiqueter <lexique> <index.pkl>   # étiquettes et profils
    python index_etiquetage.py echantillon                        # 200 titres étiquetés pour le contrôleur
    python index_etiquetage.py noter                              # un seul passage (preenregistrements/etiquetage-index.md)
"""
from __future__ import annotations

import json
import pickle
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import familles_situation as fs
import index_recherche as ir

D = Path("registre/index-prototype")
GRAINE = 20261210


def etiqueteur(chemin_lexique: str):
    t2c, _ = ir.lexique(Path(chemin_lexique))
    lex = {ir.normaliser(k): v for k, v in t2c.items() if len(k) > 3}
    maxn = max(len(k.split()) for k in lex)

    def etiqueter(titre: str) -> dict:
        w = ir.normaliser(titre).split()
        cs, termes = set(), set()
        for n in range(1, min(maxn, len(w)) + 1):
            for i in range(len(w) - n + 1):
                g = " ".join(w[i:i + n])
                if g in lex:
                    cs |= lex[g]
                    termes.add(g)
        f = fs.familles(titre)
        return {"compartiments": sorted(cs), "termes": sorted(termes), "famille": f[0] if f else None}
    return etiqueter


# --------------------------------------------------------------------------- version 2 (2026-12-02, 20 h)
# Corrections d'après les erreurs du premier contrôle (développement) : un terme du lexique ne compte que s'il désigne
# bien la chose (nom propre reconnu, lieu reconnu comme lieu, terme de plusieurs mots) ; termes « étiquette seule »
# écartés ; démonymes hors des compartiments de langue ; homonymes géographiques (New Mexico, Georgia l'État,
# Chad le prénom) ; une famille seulement si une étiquette la justifie, « marche_prix » seulement avec un mot de prix.
PRIX = re.compile(r"\b(price|prices|priced|stock price|shares?|stocks?|index|indices|oil|crude|brent|gold price|bitcoin|"
                  r"btc|crypto|yield|yields|futures|closes?|closing|rates?|dollar|euro|yen|inflation|cpi|valuation|"
                  r"market cap|cours|prix|bourse|taux)\b", re.I)
ETATS_US = {"georgia": r"\b(governor|county|atlanta|house district|state senate|georgian? (gop|democrat)|ga\b)"}
DEMONYMES = re.compile(r"^(russian|chinese|ukrainian|french|german|american|british|iranian|israeli|indian|spanish|"
                       r"arabic|japanese|korean|turkish|polish|italian)$")


def lexique_v2(chemin: Path):
    t2c = defaultdict(set)
    for l in chemin.read_text(encoding="utf-8").splitlines():
        if not l.startswith("+"):
            continue
        p = [x.strip() for x in l.split("|")]
        if len(p) < 4 or not p[1] or not p[3] or p[3] == "?":
            continue
        if len(p) > 4 and "étiquette seule" in p[4]:
            continue
        for c in p[3].split(";"):
            if c.strip():
                t2c[ir.normaliser(p[1])].add(c.strip())
    return {k: v for k, v in t2c.items() if len(k) > 3}


def etiqueter_doc(d, titre: str, lex: dict, maxn: int) -> dict:
    """Étiquettes d'un titre déjà analysé par spaCy (doc d)."""
    w = ir.normaliser(titre).split()
    brut = titre
    ents = [(e.text.lower(), e.label_) for e in d.ents]
    lieux = {ir.normaliser(t) for t, lab in ents if lab in ("GPE", "LOC", "NORP", "FAC")}
    personnes = {ir.normaliser(t) for t, lab in ents if lab in ("PERSON", "PER", "ORG")}
    propres = {ir.normaliser(t.text) for t in d if t.pos_ == "PROPN"}
    cs, termes = set(), set()
    for n in range(1, min(maxn, len(w)) + 1):
        for i in range(len(w) - n + 1):
            g = " ".join(w[i:i + n])
            if g not in lex:
                continue
            comps = set(lex[g])
            geo = all(c.startswith("espace:") for c in comps)
            if n == 1 and not (g in propres or g in lieux or any(g in p for p in personnes)):
                continue                                   # mot commun seul (business, health, space…) : trop vague
            if geo:
                if g not in lieux or any(g in p and g != p for p in personnes):
                    continue                               # « Chad Michael Murray », « Georgia » sans être un lieu
                if re.search(rf"\bnew {re.escape(g)}\b", brut, re.I):
                    continue                               # New Mexico ≠ Mexique
                if g in ETATS_US and re.search(ETATS_US[g], brut, re.I):
                    continue                               # Georgia l'État américain
            if DEMONYMES.match(g):
                comps = {c for c in comps if "langue" not in c}
            if re.search(r"\b(governor|county|state senate|house district|primary)\b", brut, re.I):
                comps = {c for c in comps if not c.startswith("elections-amerique-latine")}
            if comps:
                cs |= comps
                termes.add(g)
    f = fs.familles(titre)
    fam = f[0] if f else None
    if fam and not cs:
        fam = None                                         # une famille doit être justifiée par une étiquette
    if fam == "marche_prix" and not PRIX.search(titre):
        fam = None
    return {"compartiments": sorted(cs), "termes": sorted(termes), "famille": fam}


def etiqueter_v2(chemin_lexique: str, chemin_index: str) -> int:
    I = pickle.loads(Path(chemin_index).read_bytes())
    lex = lexique_v2(Path(chemin_lexique))
    maxn = max(len(k.split()) for k in lex)
    profils = defaultdict(lambda: {"titres": 0, "familles": Counter(), "compartiments": Counter()})
    out_e = [None] * len(I.T)
    for cle in ("en", "fr"):
        idx = [i for i, x in enumerate(I.T) if ("fr" if (x.get("langue") or "").lower().startswith("fr") else "en") == cle]
        for i, d in zip(idx, ir.nlp(cle).pipe((I.T[i]["titre"][:400] for i in idx), batch_size=512)):
            out_e[i] = etiqueter_doc(d, I.T[i]["titre"], lex, maxn)
    with (D / "etiquettes-v2.jsonl").open("w", encoding="utf-8") as f:
        for x, e in zip(I.T, out_e):
            f.write(json.dumps({"url": x["url"], "domaine": x["domaine"], **e}, ensure_ascii=False) + "\n")
            p = profils[x["domaine"]]
            p["titres"] += 1
            if e["famille"]:
                p["familles"][e["famille"]] += 1
            p["compartiments"].update(c.split(":")[0] for c in e["compartiments"])
    out = {d: {"titres": p["titres"], "familles": dict(p["familles"].most_common(8)),
               "compartiments": dict(p["compartiments"].most_common(8))} for d, p in profils.items()}
    (D / "profils-sources-v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    n_c = sum(1 for e in out_e if e["compartiments"])
    n_f = sum(1 for e in out_e if e["famille"])
    print(f"{len(I.T)} titres ; avec compartiment {n_c} ; avec famille {n_f}")
    return 0


def etiqueter(chemin_lexique: str, chemin_index: str) -> int:
    I = pickle.loads(Path(chemin_index).read_bytes())
    et = etiqueteur(chemin_lexique)
    profils = defaultdict(lambda: {"titres": 0, "familles": Counter(), "compartiments": Counter()})
    with (D / "etiquettes.jsonl").open("w", encoding="utf-8") as f:
        for x in I.T:
            e = et(x["titre"])
            f.write(json.dumps({"url": x["url"], "domaine": x["domaine"], **e}, ensure_ascii=False) + "\n")
            p = profils[x["domaine"]]
            p["titres"] += 1
            if e["famille"]:
                p["familles"][e["famille"]] += 1
            p["compartiments"].update(c.split(":")[0] for c in e["compartiments"])
    out = {d: {"titres": p["titres"], "familles": dict(p["familles"].most_common(8)),
               "compartiments": dict(p["compartiments"].most_common(8))} for d, p in profils.items()}
    (D / "profils-sources.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(I.T)} titres étiquetés ; {len(out)} profils de sources")
    return 0


def echantillon() -> int:
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    E = [json.loads(l) for l in (D / "etiquettes.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    E = [e for e in E if e["compartiments"] or e["famille"]]
    tir = random.Random(GRAINE).sample(E, 200)
    aveugle = [{"n": i, "titre": titres[e["url"]], "domaine": e["domaine"],
                "compartiments_proposes": e["compartiments"], "famille_proposee": e["famille"],
                "termes_reconnus": e["termes"]} for i, e in enumerate(tir, 1)]
    (D / "etiquetage-echantillon.json").write_text(json.dumps(aveugle, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"200 titres tirés parmi {len(E)} étiquetés")
    return 0


def noter() -> int:
    J = json.loads((D / "etiquetage-jugements.json").read_text(encoding="utf-8"))
    c_j = c_n = f_j = f_n = t_ok = 0
    for x in J:
        for c in x.get("compartiments") or []:
            c_n += 1
            c_j += bool(c["juste"])
        if x.get("famille") is not None:
            f_n += 1
            f_j += bool(x["famille"]["juste"])
        t_ok += bool(x.get("titre_bien_classe"))
    res = {"compartiments": {"jugés": c_n, "justes": c_j, "justesse": round(c_j / c_n, 4) if c_n else None},
           "familles": {"jugées": f_n, "justes": f_j, "justesse": round(f_j / f_n, 4) if f_n else None},
           "titres_bien_classes": round(t_ok / len(J), 4), "n_titres": len(J),
           "passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    res["atteint"] = {"compartiments": bool(res["compartiments"]["justesse"] and res["compartiments"]["justesse"] >= 0.85),
                      "familles": bool(res["familles"]["justesse"] and res["familles"]["justesse"] >= 0.85)}
    (D / "etiquetage-resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


# --------------------------------------------------------------------------- version 3 (2026-12-02, 20 h 05)
# Cooccurrence (accord de l'auteur, 20 h 00). Le lexique dit de quoi un terme PEUT parler ; le reste du titre dit de
# quoi il parle. Un sous-compartiment thématique proposé par un terme n'est confirmé que si le titre contient aussi un
# autre terme de ce sous-compartiment ou un « mot compagnon » de ce sous-compartiment ; sinon l'étiquette remonte au
# compartiment général (« dirigeants-elus:executifs » → « dirigeants-elus »). Les mots compagnons sont appris sans
# étiquette humaine sur tout l'index : titres « ancres » où au moins deux termes différents proposent le
# sous-compartiment ; mot présent dans au moins MIN_ANCRE ancres et au moins RAPPORT fois plus fréquent dans les
# ancres que dans l'index. Lieux (« espace: ») inchangés.
MIN_ANCRE, RAPPORT, MIN_ANCRES_SC = 3, 5.0, 10


def _mots(titre: str) -> set[str]:
    from spacy.lang.en.stop_words import STOP_WORDS as EN
    from spacy.lang.fr.stop_words import STOP_WORDS as FR
    return {w for w in ir.normaliser(titre).split() if len(w) > 2 and w not in EN and w not in FR and not w.isdigit()}


def _paires(e: dict, lex: dict) -> list[tuple[str, str]]:
    """(terme, sous-compartiment) d'une étiquette v2."""
    cs = set(e["compartiments"])
    return [(t, c) for t in e["termes"] for c in sorted(lex.get(t, ()) & cs)]


def compagnons(lex: dict, titres: dict, E: list[dict]):
    """Mots compagnons de chaque (sous-compartiment, terme déclencheur), appris en laissant ce terme de côté : les titres
    qui ne doivent leur étiquette qu'à ce terme n'entrent pas dans le calcul (sinon « OpenAI » confirmerait « OpenAI »)."""
    total = Counter()
    par_c, n_c = defaultdict(Counter), Counter()
    par_cg, n_cg = defaultdict(Counter), Counter()
    for e in E:
        m = _mots(titres[e["url"]])
        total.update(m)
        par_sc = defaultdict(set)
        for t, c in _paires(e, lex):
            if not c.startswith("espace:"):
                par_sc[c].add(t)
        for c, ts in par_sc.items():
            par_c[c].update(m); n_c[c] += 1
            if len(ts) == 1:
                g = next(iter(ts))
                par_cg[(c, g)].update(m); n_cg[(c, g)] += 1
    n_tot = len(E)

    def compagnons_de(c: str, g: str) -> set[str]:
        n = n_c[c] - n_cg[(c, g)]
        if n < MIN_ANCRES_SC:
            return set()
        k = par_c[c] - par_cg[(c, g)]
        return {w for w, x in k.items() if x >= MIN_ANCRE and (x / n) / (total[w] / n_tot) >= RAPPORT}
    return compagnons_de


def etiqueter_v3_un(e: dict, titre: str, lex: dict, comp: dict) -> dict:
    mots = _mots(titre)
    par_sc = defaultdict(set)
    for t, c in _paires(e, lex):
        par_sc[c].add(t)
    garde, remonte = set(), set()
    for c in e["compartiments"]:
        ts = par_sc.get(c, set())
        if c.startswith("espace:") or len(ts) >= 2:
            garde.add(c)
            continue
        g = next(iter(ts)) if ts else ""
        propres = set(g.split())
        if (comp(c, g) & mots) - propres:
            garde.add(c)
        else:
            remonte.add(c.split(":")[0])
    cs = sorted(garde | {p for p in remonte if not any(g.startswith(p + ":") for g in garde)})
    fam = e["famille"]
    if fam and not cs:
        fam = None                       # comme en v2 (la règle plus stricte perdait surtout des familles justes)
    return {"compartiments": cs, "termes": e["termes"], "famille": fam,
            "remontes": sorted(remonte)}


def etiqueter_v3(chemin_lexique: str) -> int:
    lex = lexique_v2(Path(chemin_lexique))
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    E = [json.loads(l) for l in (D / "etiquettes-v2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    comp = compagnons(lex, titres, E)
    n_c = n_f = n_r = 0
    with (D / "etiquettes-v3.jsonl").open("w", encoding="utf-8") as f:
        for e in E:
            v = etiqueter_v3_un(e, titres[e["url"]], lex, comp)
            f.write(json.dumps({"url": e["url"], "domaine": e["domaine"], **v}, ensure_ascii=False) + "\n")
            n_c += bool(v["compartiments"]); n_f += bool(v["famille"]); n_r += bool(v["remontes"])
    print(f"{len(E)} titres ; avec compartiment {n_c} ; avec famille {n_f} ; avec une étiquette remontée {n_r}")
    return 0


if __name__ == "__main__":
    m = sys.argv[1]
    raise SystemExit(etiqueter(sys.argv[2], sys.argv[3]) if m == "etiqueter" else echantillon() if m == "echantillon"
                     else noter())
