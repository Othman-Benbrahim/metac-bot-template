"""Recherche dans le prototype d'index (preenregistrements/index-prototype.md, 2026-12-02). Sans réseau, sans coût.

    python index_recherche.py preparer <lexique>   # annote les titres (spaCy, lexique), cherche A et B, prépare le
                                                   # fichier aveugle du contrôleur (moteurs cachés)
    python index_recherche.py noter                # un seul passage ; registre/index-prototype/resultat.json
<lexique> : listes/valides.txt de lecteur-local.
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

D = Path("registre/index-prototype")
GRAINE = 20261209
_NLP: dict = {}


def nlp(langue: str):
    cle = "fr" if (langue or "").lower().startswith("fr") else "en"
    if cle not in _NLP:
        import spacy
        _NLP[cle] = spacy.load("fr_core_news_sm" if cle == "fr" else "en_core_web_sm")
    return _NLP[cle]


def jetons(texte: str, langue: str = "en") -> list[str]:
    """Lemmes des mots pleins et entités nommées (en un seul jeton)."""
    d = nlp(langue)(texte[:400])
    out = [t.lemma_.lower() for t in d if t.is_alpha and not t.is_stop and len(t) > 1]
    out += ["ENT:" + e.text.lower().replace(" ", "_") for e in d.ents]
    out += [t.text for t in d if t.like_num]
    return out


def lexique(chemin: Path) -> tuple[dict[str, set], dict[str, set]]:
    """terme (minuscule) → compartiments ; compartiment → termes. Lignes « + » seulement."""
    t2c, c2t = defaultdict(set), defaultdict(set)
    for l in chemin.read_text(encoding="utf-8").splitlines():
        if not l.startswith("+"):
            continue
        p = [x.strip() for x in l.split("|")]
        if len(p) < 4 or not p[1] or not p[3] or p[3] == "?":
            continue
        for c in p[3].split(";"):
            c = c.strip()
            if c:
                t2c[p[1].lower()].add(c)
                c2t[c].add(p[1].lower())
    return t2c, c2t


def termes_reconnus(texte: str, t2c: dict) -> list[str]:
    tl = " " + re.sub(r"[^\w\s-]", " ", texte.lower()) + " "
    return [t for t in t2c if len(t) > 3 and f" {t} " in tl]


def preparer(chemin_lexique: str) -> int:
    from rank_bm25 import BM25Okapi
    T = [json.loads(l) for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    Q = json.loads((D / "requetes.json").read_text(encoding="utf-8"))["requetes"]
    K = json.loads((D / "keenable.json").read_text(encoding="utf-8"))
    t2c, c2t = lexique(Path(chemin_lexique))
    corpus = [None] * len(T)                       # annotation par lots (spaCy, analyseur de dépendances coupé)
    for cle in ("en", "fr"):
        idx = [i for i, x in enumerate(T) if ("fr" if (x.get("langue") or "").lower().startswith("fr") else "en") == cle]
        for i, d in zip(idx, nlp(cle).pipe((T[i]["titre"][:400] for i in idx), batch_size=512,
                                             disable=["parser"])):
            corpus[i] = ([t.lemma_.lower() for t in d if t.is_alpha and not t.is_stop and len(t) > 1]
                         + ["ENT:" + e.text.lower().replace(" ", "_") for e in d.ents] + [t.text for t in d if t.like_num])
    bm = BM25Okapi(corpus)
    h = random.Random(GRAINE)
    aveugle, cles = [], {}
    for q in Q:
        jq = jetons(q["requete"], "en")
        sa = bm.get_scores(jq)
        top_a = [i for i in sorted(range(len(T)), key=lambda i: -sa[i])[:5] if sa[i] > 0]
        reconnus = termes_reconnus(q["requete"], t2c)
        ajout = []
        for t in reconnus:
            for c in t2c[t]:
                ajout += [u for u in sorted(c2t[c]) if u not in reconnus]
        ajout = list(dict.fromkeys(ajout))[:5]
        jb = jq + [j for u in ajout for j in jetons(u, "en")]
        poids = [1.0] * len(jq) + [0.5] * (len(jb) - len(jq))
        sb = [0.0] * len(T)
        for j, w in zip(jb, poids):
            s_j = bm.get_scores([j])
            for i in range(len(T)):
                sb[i] += w * s_j[i]
        top_b = [i for i in sorted(range(len(T)), key=lambda i: -sb[i])[:5] if sb[i] > 0]
        res = {}
        for moteur, liste in (("A", [T[i] for i in top_a]), ("B", [T[i] for i in top_b])):
            for x in liste:
                res.setdefault(x["url"], {"titre": x["titre"], "domaine": x["domaine"], "date": x.get("date"),
                                          "moteurs": []})["moteurs"].append(moteur)
        for x in (K.get(q["id"]) or {}).get("resultats") or []:
            m = re.match(r"\[(.*?)\]\s*(.*?)\s+—\s+(\S+)", x["ligne"])
            titre = m.group(2) if m else x["ligne"]
            date = None if not m or m.group(1) == "s.d." else m.group(1)
            res.setdefault(x["url"], {"titre": titre, "domaine": urlparse(x["url"]).netloc.removeprefix("www."),
                                      "date": date, "moteurs": []})["moteurs"].append("K")
        items = list(res.items())
        h.shuffle(items)
        aveugle.append({"id": q["id"], "question": q["requete"], "date_question": q.get("date"),
                        "resultats": [{"r": k, "titre": v["titre"], "domaine": v["domaine"], "date": v["date"]}
                                      for k, (_, v) in enumerate(items)]})
        cles[q["id"]] = {"resultats": [{"r": k, "url": u, "domaine": v["domaine"], "moteurs": v["moteurs"]}
                                       for k, (u, v) in enumerate(items)], "termes_ajoutes": ajout}
    (D / "aveugle.json").write_text(json.dumps(aveugle, ensure_ascii=False, indent=0), encoding="utf-8")
    (D / "cles.json").write_text(json.dumps(cles, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(T)} titres indexés ; {len(Q)} requêtes ; {sum(len(a['resultats']) for a in aveugle)} résultats à juger")
    return 0


def noter() -> int:
    C = json.loads((D / "cles.json").read_text(encoding="utf-8"))
    J = {x["id"]: {r["r"]: bool(r["utile"]) for r in x["jugements"]}
         for x in json.loads((D / "jugements.json").read_text(encoding="utf-8"))}
    stats = {m: {"succes": 0, "utiles": 0, "rendus": 0} for m in ("A", "B", "K")}
    compl, n = 0, 0
    for qid, c in C.items():
        if qid not in J:
            continue
        n += 1
        for m in stats:
            mine = [r for r in c["resultats"] if m in r["moteurs"]]
            u = [r for r in mine if J[qid].get(r["r"])]
            stats[m]["succes"] += bool(u)
            stats[m]["utiles"] += len(u)
            stats[m]["rendus"] += len(mine)
        dom_k = {r["domaine"] for r in c["resultats"] if "K" in r["moteurs"]}
        compl += any(J[qid].get(r["r"]) and ("A" in r["moteurs"] or "B" in r["moteurs"]) and r["domaine"] not in dom_k
                     for r in c["resultats"])
    res = {m: {"succes_a_5": round(s["succes"] / n, 4), "precision_a_5": round(s["utiles"] / s["rendus"], 4) if s["rendus"] else None,
               "resultats_rendus": s["rendus"]} for m, s in stats.items()}
    meilleur = max(res["A"]["succes_a_5"], res["B"]["succes_a_5"])
    out = {"n_questions": n, "moteurs": res, "complementarite": round(compl / n, 4),
           "apporte": bool(meilleur >= 0.8 * res["K"]["succes_a_5"] or compl / n >= 0.15),
           "passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    (D / "resultat.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(preparer(sys.argv[2]) if sys.argv[1] == "preparer" else noter())


# --------------------------------------------------------------------------- version 2 : bruit (2026-12-02, 19 h 35)
# Feuille de route de l'auteur (19 h 32) : corriger le bruit d'abord. Développement sur les 33 questions du premier
# banc (déjà vues) ; la mesure se fera sur de nouvelles questions, préenregistrée.
MOIS_MOTS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
             "november", "december", "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre", "monday", "tuesday", "wednesday", "thursday", "friday",
             "saturday", "sunday", "today", "tomorrow", "week", "month", "year", "day", "noon", "et", "est", "pm", "am"}
ENT_BRUIT = {"DATE", "TIME", "CARDINAL", "ORDINAL", "PERCENT", "MONEY", "QUANTITY"}
ENT_FORTES = {"PERSON", "ORG", "GPE", "LOC", "NORP", "FAC", "EVENT", "PER", "MISC", "PRODUCT", "WORK_OF_ART", "LAW"}
GENERIQUES = {"home", "accueil", "news", "latest news", "actualités", "homepage", "index", "search", "contact",
              "about", "about us", "subscribe", "login", "markets", "stock quote", "page not found"}


def titre_valable(titre: str) -> bool:
    """Écarte les titres sans contenu : adresse en guise de titre, page générique, trop court."""
    t = titre.strip().lower()
    if not t or t.startswith(("http://", "https://", "www.")) or "/" in t and " " not in t:
        return False
    if t in GENERIQUES or re.fullmatch(r"[\W\d_]+", t):
        return False
    return len(re.findall(r"[^\W\d_]{2,}", t)) >= 3


def normaliser(titre: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", titre.lower())).strip()


def jetons_v2(d) -> tuple[list[str], set[str]]:
    """Lemmes pleins sans dates ni nombres, et entités « fortes » (acteurs, lieux, organisations, événements)."""
    lem = [t.lemma_.lower() for t in d if t.is_alpha and not t.is_stop and len(t) > 1 and t.lemma_.lower() not in MOIS_MOTS
           and t.ent_type_ not in ENT_BRUIT]
    ents = {e.text.lower().strip() for e in d.ents if e.label_ in ENT_FORTES and len(e.text) > 2}
    ents = {re.sub(r"^(the|will|did|does|is|has|le|la|les)\s+", "", e) for e in ents}
    return lem + ["ENT:" + e.replace(" ", "_") for e in ents], ents


class IndexV2:
    def __init__(self, T: list[dict]):
        from rank_bm25 import BM25Okapi
        vus, garde = set(), []
        for x in T:                                       # titres vides écartés ; dépêches reprises dédoublonnées
            if not titre_valable(x["titre"]):
                continue
            n = normaliser(x["titre"])
            if n in vus:
                continue
            vus.add(n)
            garde.append(x)
        self.T = garde
        self.corpus, self.titres_bas = [None] * len(garde), [normaliser(x["titre"]) for x in garde]
        for cle in ("en", "fr"):
            idx = [i for i, x in enumerate(garde) if ("fr" if (x.get("langue") or "").lower().startswith("fr") else "en") == cle]
            for i, d in zip(idx, nlp(cle).pipe((garde[i]["titre"][:400] for i in idx), batch_size=512,
                                                 disable=["parser"])):
                self.corpus[i] = jetons_v2(d)[0]
        self.bm = BM25Okapi(self.corpus)

    def chercher(self, requete: str, k: int = 5) -> list[dict]:
        jq, ents = jetons_v2(nlp("en")(requete[:400]))
        if not jq:
            return []
        s = self.bm.get_scores(jq)
        ordre = [i for i in sorted(range(len(self.T)), key=lambda i: -s[i]) if s[i] > 0][:400]
        if ents:                                          # homonymes : une entité de la question doit être dans le titre
            avec = [i for i in ordre if any(normaliser(e) in self.titres_bas[i] for e in ents)]
            if avec:                                      # mieux vaut peu de résultats justes que du remplissage
                ordre = avec
        return [self.T[i] for i in ordre[:k]]
