"""Filtre anti-bruit de l'index (preenregistrements/filtre-bruit.md, 2026-12-03, 8 h).

Demande de l'auteur (7 h 52, 7 h 56) : retirer du registre les titres sans rapport, de près ou de loin, avec les
thèmes traités, avant de comparer notre index à Keenable. Deux outils testés côte à côte :
- L : liste de termes d'exclusion sans ambiguïté (écrite avant tout calcul) ;
- M : catégorie « hors sujet » lue par le modèle de plongements (descriptions en phrases) ; titre écarté s'il est plus
  proche du hors-sujet que de tous les vrais domaines ;
- L+M : l'un ou l'autre.

    python filtre_bruit.py preparer   # ici : échantillon de mesure (300 titres neufs)
    python filtre_bruit.py liste      # ici : décisions de L sur l'échantillon
    python filtre_bruit.py calculer   # workflow GitHub : décisions de M sur l'échantillon et sur tout l'index
    python filtre_bruit.py noter
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

D = Path("registre/index-prototype")
B = D / "bruit"
MODELE = os.environ.get("MODELE_CONTEXTE") or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
GRAINE = 20261218

# L : termes sans ambiguïté (mot entier, insensible à la casse). Pas de mots à double sens (Gemini, Kings, Mercury…).
LISTE = [
    r"horoscopes?", r"zodiac", r"astrolog\w*", r"tarot", r"hor[oó]scopo", r"horoskop",
    r"recipes?", r"recettes?", r"recetas?", r"rezepte?",
    r"promo codes?", r"coupons?", r"discount codes?", r"codes? promo", r"bons? plans?", r"deals? of the day",
    r"best deals", r"black friday deals?", r"cyber monday deals?", r"\d+% off",
    r"wordle", r"crossword", r"sudoku", r"connections hints?", r"mots fléchés", r"mots croisés",
    r"lottery results", r"lotto results", r"powerball numbers", r"mega millions numbers", r"résultats? du loto",
    r"red carpet", r"skincare", r"makeup", r"maquillage", r"outfits?", r"hairstyles?",
    r"weight loss tips", r"dating tips", r"where to watch", r"how to watch", r"live stream free",
    r"tv tonight", r"what's on tv", r"programme tv",
]
R_LISTE = re.compile(r"\b(" + "|".join(LISTE) + r")\b", re.I)

HORS_SUJET = [   # descriptions en phrases ; ce qui ne sert à aucune question de prévision sur l'actualité
    "vie privée et ragots de célébrités, people, mariages et ruptures de stars, tenues sur le tapis rouge",
    "celebrity gossip, stars' relationships, red carpet looks, reality TV contestants",
    "divertissement : séries, émissions de télévision, épisodes, jeux télévisés, critiques de films",
    "entertainment: TV shows, episodes, series recap, game shows, movie reviews, streaming picks",
    "mode de vie : cuisine, recettes, voyages, décoration, beauté, bien-être, conseils pratiques",
    "lifestyle: recipes, cooking, travel tips, home decor, beauty, wellness, shopping advice, deals",
    "horoscope, astrologie, jeux, mots croisés, loterie",
    "horoscope, astrology, puzzles, crossword, lottery numbers",
    "fait divers local sans portée générale : accident de la route, incendie de maison, chien perdu",
    "local minor news: car crash, house fire, lost pet, school event, neighborhood story",
    "résultat d'un match amateur ou universitaire, statistiques d'un joueur dans un match ordinaire",
    "college or high school game recap, a player's stats in a regular-season game",
]


def _titres():
    sys.path.insert(0, ".")
    from index_recherche import normaliser, titre_valable
    vus, vus_t, T = set(), set(), []
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            c = normaliser(x["titre"])
            if x["url"] not in vus and c not in vus_t and titre_valable(x["titre"]):
                vus.add(x["url"]); vus_t.add(c)
                T.append(x)
    return T


def preparer() -> int:
    T = _titres()
    deja = set()
    for f in ("etiquetage-echantillon.json", "etiquetage-echantillon-v2.json", "etiquetage-echantillon-v3.json",
              "contexte/test.json", "domaines/test.json", "domaines-v2/test.json"):
        deja |= {a["titre"] for a in json.loads((D / f).read_text(encoding="utf-8"))}
    cand = [x for x in T if x["titre"] not in deja]
    tir = random.Random(GRAINE).sample(cand, 300)
    B.mkdir(parents=True, exist_ok=True)
    (B / "echantillon.json").write_text(json.dumps(
        [{"n": i, "titre": x["titre"], "site": x["domaine"], "url": x["url"]} for i, x in enumerate(tir, 1)],
        ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"index nettoyé : {len(T)} titres ; échantillon : 300")
    return 0


def liste() -> int:
    E = json.loads((B / "echantillon.json").read_text(encoding="utf-8"))
    out = [{"n": x["n"], "L_ecarte": bool(R_LISTE.search(x["titre"]))} for x in E]
    (B / "decisions-L.json").write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(sum(o["L_ecarte"] for o in out), "titres écartés par la liste sur 300")
    return 0


def calculer() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    desc = json.loads((D / "domaines-v2" / "descriptions.json").read_text(encoding="utf-8"))["domaines"]
    m = SentenceTransformer(MODELE, device="cpu")
    V = [m.encode(v, normalize_embeddings=True) for v in desc.values()]
    H = m.encode(HORS_SUJET, normalize_embeddings=True)

    def decider(titres):
        t = m.encode(titres, normalize_embeddings=True, batch_size=128, show_progress_bar=False)
        dom = np.stack([(t @ v.T).max(1) for v in V], 1).max(1)
        hs = (t @ H.T).max(1)
        return hs > dom, dom, hs

    E = json.loads((B / "echantillon.json").read_text(encoding="utf-8"))
    e, dom, hs = decider([x["titre"] for x in E])
    (B / "decisions-M.json").write_text(json.dumps(
        [{"n": x["n"], "M_ecarte": bool(e[i]), "dom": round(float(dom[i]), 3), "hs": round(float(hs[i]), 3)}
         for i, x in enumerate(E)], indent=0), encoding="utf-8")
    T = _titres()
    n_m = n_l = 0
    with (B / "index-decisions.jsonl").open("w", encoding="utf-8") as f:
        for a in range(0, len(T), 4096):
            lot = T[a:a + 4096]
            e, _, _ = decider([x["titre"][:300] for x in lot])
            for i, x in enumerate(lot):
                l = bool(R_LISTE.search(x["titre"]))
                n_m += bool(e[i]); n_l += l
                f.write(json.dumps({"url": x["url"], "M": bool(e[i]), "L": l}) + "\n")
    print(f"échantillon : {int(sum(1 for i in range(len(E)) if e is not None))} ; index : {len(T)} titres, "
          f"M écarte {n_m}, L écarte {n_l}")
    return 0


def noter() -> int:
    J = {j["n"]: bool(j["utile"]) for j in json.loads((B / "jugements.json").read_text(encoding="utf-8"))}
    L = {x["n"]: x["L_ecarte"] for x in json.loads((B / "decisions-L.json").read_text(encoding="utf-8"))}
    M = {x["n"]: x["M_ecarte"] for x in json.loads((B / "decisions-M.json").read_text(encoding="utf-8"))}
    bruit = [n for n, u in J.items() if not u]
    utiles = [n for n, u in J.items() if u]
    res = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "n": len(J),
           "bruit": len(bruit), "utiles": len(utiles)}
    for nom, ec in (("L", L), ("M", M), ("L+M", {n: L[n] or M[n] for n in J})):
        rb = sum(ec[n] for n in bruit) / len(bruit) if bruit else None
        ru = sum(ec[n] for n in utiles) / len(utiles) if utiles else None
        gardes = [n for n in J if not ec[n]]
        res[nom] = {"bruit_retire": round(rb, 4), "utiles_retires": round(ru, 4),
                    "utiles_retires_n": sum(ec[n] for n in utiles),
                    "proprete_apres": round(sum(J[n] for n in gardes) / len(gardes), 4),
                    "atteint": bool(rb >= 0.5 and ru <= 0.03)}
    res["proprete_avant"] = round(len(utiles) / len(J), 4)
    (B / "resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit({"preparer": preparer, "liste": liste, "calculer": calculer, "noter": noter}[sys.argv[1]]())
