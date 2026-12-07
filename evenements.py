"""Reprises et événements dans les résultats de recherche (2026-12-07, accord de l'auteur à 19 h 20, d'après RSSMonster,
docs/events.md : « An Event groups articles that report on the same real-world occurrence »).

Deux niveaux :
- REPRISE : la même dépêche reprise par plusieurs sites (titres presque identiques une fois normalisés). Se repère sans
  réglage : actif tout de suite. Une dépêche reprise trente fois ne compte que pour UNE source indépendante.
- ÉVÉNEMENT : des articles différents sur le même fait. Comme RSSMonster : ressemblance de sens (cosinus des vecteurs
  de titres) au-dessus d'un seuil, ET dates proches (1 jour d'écart au plus), ET au moins un mot du titre en commun.
  Le seuil de RSSMonster (0,84) vaut pour son modèle de vecteurs, pas pour le nôtre : il est fixé par la règle
  préenregistrée (preenregistrements/evenements.md) à partir de 30 paires jugées par l'auteur. Tant qu'il n'est pas
  fixé (registre/evenements-seuil.json absent), seuls les regroupements de reprises sont faits.

Sources indépendantes d'un groupe : nombre de sites distincts, une fois chaque grappe de reprises réduite à son premier
article. Ce n'est pas une note de vérité : seulement « combien de rédactions différentes en parlent ».

    uv run python evenements.py paires            # serveur : tire les 30 paires à juger (registre/evenements-paires.json)
    uv run python evenements.py seuil OONNO…      # applique la règle préenregistrée aux réponses de l'auteur
"""
from __future__ import annotations

import json
import random
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ICI = Path(__file__).resolve().parent
SEUIL_F = ICI / "registre" / "evenements-seuil.json"
PAIRES_F = ICI / "registre" / "evenements-paires.json"
JACCARD_REPRISE = 0.6
ECART_JOURS = 1
BORNES = [0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 1.0001]   # 6 tranches de cosinus, 5 paires chacune
PAR_TRANCHE = 5
GRAINE = 20261208
PART_OUI = 0.8
VIDES = set("will the a an of to in on at by for and or is are be as with from before after than more less says said "
            "new over into about amid after its it their this that these those has have had was were not but who what "
            "le la les un une des du de et ou en au aux sur pour par avec dans est sera son sa ses qui que pas plus "
            "der die das und von mit den dem el los las del por para con una".split())


def domaine(lien: str) -> str:
    h = urlparse(lien or "").netloc.lower()
    return h[4:] if h.startswith("www.") else h


def mots(titre: str) -> frozenset[str]:
    """Mots significatifs d'un titre : minuscules, sans accents, sans le nom du site en fin de titre (« … - Reuters »)."""
    t = titre or ""
    for sep in (" - ", " | ", " – ", " — "):
        if sep in t:
            tete, fin = t.rsplit(sep, 1)
            if len(fin.split()) <= 4 and len(tete.split()) >= 4:
                t = tete
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return frozenset(w for w in re.findall(r"\w+", t) if len(w) > 2 and w not in VIDES)


def reprise(a: frozenset, b: frozenset) -> bool:
    if not a or not b:
        return False
    if min(len(a), len(b)) < 3:
        return a == b
    return len(a & b) / len(a | b) >= JACCARD_REPRISE


def _jour(r: dict) -> date | None:
    try:
        return date.fromisoformat(str(r.get("date") or "")[:10])
    except ValueError:
        return None


def independantes(membres: list[dict]) -> int:
    """Sites distincts, chaque grappe de reprises comptée une fois (par son premier article)."""
    reps: list[tuple[frozenset, str]] = []
    for r in membres:
        m = mots(r.get("titre") or "")
        if not any(reprise(m, x) for x, _ in reps):
            reps.append((m, domaine(r.get("lien") or "")))
    return len({d for _, d in reps if d})


def regrouper(resultats: list[dict], vecteurs: dict | None = None, seuil: float | None = None) -> list[list[int]]:
    """Groupes d'indices dans l'ordre des résultats (le premier de chaque groupe est sa tête). Reprises toujours ;
    événements si `seuil` et des vecteurs (lien → vecteur normalisé) sont donnés."""
    M = [mots(r.get("titre") or "") for r in resultats]
    J = [_jour(r) for r in resultats]
    groupes: list[list[int]] = []
    for i, r in enumerate(resultats):
        place = None
        for g in groupes:
            # reprise : même dépêche, avec un membre quelconque du groupe
            if any(reprise(M[i], M[k]) for k in g):
                place = g
                break
        if place is None and seuil is not None and vecteurs:
            vi = vecteurs.get(r.get("lien"))
            if vi is not None:
                for g in groupes:
                    t = g[0]
                    vt = vecteurs.get(resultats[t].get("lien"))
                    if vt is None:
                        continue
                    proche = J[i] and J[t] and abs((J[i] - J[t]).days) <= ECART_JOURS
                    if proche and (M[i] & M[t]) and float(vi @ vt) >= seuil:
                        place = g
                        break
        if place is None:
            groupes.append([i])
        else:
            place.append(i)
    return groupes


def annoter(resultats: list[dict], vecteurs: dict | None = None, seuil: float | None = None) -> list[dict]:
    """Ajoute à chaque résultat : evenement (numéro de groupe), tete (premier du groupe), n_groupe, independantes,
    reprise (vrai si c'est une reprise de la tête). L'ordre ne change pas ; la page replie les groupes."""
    for num, g in enumerate(regrouper(resultats, vecteurs, seuil)):
        membres = [resultats[k] for k in g]
        ind = independantes(membres)
        mt = mots(membres[0].get("titre") or "")
        for j, k in enumerate(g):
            r = resultats[k]
            r["evenement"], r["tete"], r["n_groupe"], r["independantes"] = num, j == 0, len(g), ind
            r["reprise"] = j > 0 and reprise(mots(r.get("titre") or ""), mt)
    return resultats


def seuil_actuel(f: Path = SEUIL_F) -> float | None:
    try:
        s = json.loads(f.read_text(encoding="utf-8")).get("seuil")
        return float(s) if s is not None else None
    except (OSError, ValueError, TypeError):
        return None


def vecteurs_de(v, liens: list[str]) -> dict:
    import recherche_hybride as rh
    garde, m = rh.matrice(v, liens)
    return {l: m[i] for i, l in enumerate(garde)}


# ---------- étalonnage préenregistré ----------
def tirer_paires(docs: dict[str, tuple], vec: dict, graine: int = GRAINE, maxi: int = 4000) -> list[dict]:
    """docs : lien → (titre, date). Paires de sites différents, dates à 1 jour au plus, pas des reprises, réparties
    dans les 6 tranches de cosinus (5 par tranche), puis mélangées."""
    import numpy as np
    rnd = random.Random(graine)
    liens = [l for l in docs if l in vec and _jour({"date": docs[l][1]})]
    rnd.shuffle(liens)
    liens = liens[:maxi]
    if len(liens) < 2:
        return []
    m = np.vstack([vec[l] for l in liens]).astype(np.float32)
    S = m @ m.T
    tranches: list[list[tuple[int, int]]] = [[] for _ in range(len(BORNES) - 1)]
    jours = [_jour({"date": docs[l][1]}) for l in liens]
    doms = [domaine(l) for l in liens]
    mt = [mots(docs[l][0]) for l in liens]
    I, Jj = np.nonzero(np.triu(S >= BORNES[0], k=1))
    for i, j in zip(I.tolist(), Jj.tolist()):
        s = float(S[i, j])
        if doms[i] == doms[j] or abs((jours[i] - jours[j]).days) > ECART_JOURS:
            continue
        if reprise(mt[i], mt[j]) or not (mt[i] & mt[j]):
            continue
        for b in range(len(BORNES) - 1):
            if BORNES[b] <= s < BORNES[b + 1]:
                tranches[b].append((i, j))
                break
    out = []
    for b, L in enumerate(tranches):
        for i, j in rnd.sample(L, min(PAR_TRANCHE, len(L))):
            out.append({"titre_a": docs[liens[i]][0], "lien_a": liens[i], "titre_b": docs[liens[j]][0],
                        "lien_b": liens[j], "cos": round(float(S[i, j]), 4), "tranche": BORNES[b]})
    rnd.shuffle(out)
    for k, p in enumerate(out, 1):
        p["n"] = k
    return out


def choisir_seuil(paires: list[dict], reponses: str) -> dict:
    """Règle préenregistrée : le plus petit bord s parmi 0,65 … 0,90 tel que, parmi les paires de cosinus ≥ s
    (au moins 5), au moins 80 % soient jugées « même fait » (O). Sinon : pas de seuil (reprises seulement).
    Les « ? » (ne sait pas) sont retirés du calcul."""
    rep = [c for c in reponses.upper() if c in "ON?"]
    if len(rep) != len(paires):
        raise ValueError(f"{len(rep)} réponses pour {len(paires)} paires")
    J = [(p["cos"], c == "O") for p, c in zip(paires, rep) if c != "?"]
    for s in BORNES[:-1]:
        dessus = [o for cos, o in J if cos >= s]
        if len(dessus) >= 5 and sum(dessus) / len(dessus) >= PART_OUI:
            return {"seuil": s, "paires_au_dessus": len(dessus), "part_oui": round(sum(dessus) / len(dessus), 3),
                    "jugees": len(J)}
    return {"seuil": None, "jugees": len(J), "motif": "aucun bord n'atteint 80 % de « même fait »"}


def principal(argv: list[str]) -> int:
    if argv[1:2] == ["paires"]:
        from datetime import timedelta
        import recherche_hybride as rh
        import recherche_index as ri
        c, v = ri.ouvrir(), rh.ouvrir_vecteurs()
        depuis = (date.today() - timedelta(days=30)).isoformat()
        docs = {l: (t, d) for l, (t, d, s, g, fr) in rh.candidats(c, depuis).items()}
        P = tirer_paires(docs, vecteurs_de(v, list(docs)))
        PAIRES_F.parent.mkdir(parents=True, exist_ok=True)
        PAIRES_F.write_text(json.dumps({"date": date.today().isoformat(), "paires": P}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        from collections import Counter
        print(json.dumps({"paires": len(P), "par_tranche": dict(Counter(p["tranche"] for p in P))}))
        return 0
    if argv[1:2] == ["seuil"] and len(argv) > 2:
        P = json.loads(PAIRES_F.read_text(encoding="utf-8"))["paires"]
        P = sorted(P, key=lambda p: p["n"])
        r = choisir_seuil(P, argv[2])
        r.update(date=date.today().isoformat(), reponses=argv[2].upper(),
                 regle="preenregistrements/evenements.md")
        SEUIL_F.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
