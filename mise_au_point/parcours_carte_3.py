"""Troisième essai préenregistré : parcours obligatoire, outil réparé (preenregistrements/parcours-carte-3.md, validé
par l'auteur le 2026-12-16 à 14 h 43). UNE seule passe. Reprend parcours_carte.py et parcours_carte_2.py.

Changements, et seulement eux : noms anglais des compartiments (traduits AVANT la passe, fichier figé), « trouver »
dans les deux langues et jamais vide (trigrammes), amorce (le programme lance « trouver » sur le titre).

    uv run python mise_au_point/parcours_carte_3.py traduire   # étape 1 : registre/carte-noms-anglais.json
    uv run python mise_au_point/parcours_carte_3.py            # étape 2 : la passe
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parcours_carte as pc  # noqa: E402
import parcours_carte_2 as pc2  # noqa: E402

RACINE = pc.RACINE
NOMS = RACINE / "registre" / "carte-noms-anglais.json"
SORTIE = RACINE / "registre" / "parcours-carte-3.json"
JOURNAL = RACINE / "registre" / "parcours-carte-3-episodes.jsonl"


# ---------------------------------------------------------------- étape 1 : traduction des noms
def traduire(M) -> dict:
    C = pc.charger_carte()
    ids = sorted(C["noeuds"])
    out = {}
    for i in range(0, len(ids), 40):
        lot = [{"id": k, "nom": C["noeuds"][k]["nom"], "elements": C["noeuds"][k]["elements"][:8]} for k in ids[i:i + 40]]
        msg = [{"role": "user", "content": "Translate these French map compartment names and elements into short English. "
                "Return ONLY a JSON object mapping each id to {\"nom\": \"...\", \"elements\": [\"...\"]}.\n"
                + json.dumps(lot, ensure_ascii=False)}]
        t = M(msg)
        m = re.search(r"\{.*\}", t, re.S)
        try:
            js = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            js = {}
        for k, v in js.items():
            if k in C["noeuds"] and isinstance(v, dict):
                out[k] = {"nom": str(v.get("nom", "")), "elements": [str(e) for e in (v.get("elements") or [])]}
    return out


# ---------------------------------------------------------------- outil réparé
def trigrammes(s: str) -> set[str]:
    s = f"  {pc.norm(s)} "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def preparer(C: dict, noms: dict) -> dict:
    for k, n in C["noeuds"].items():
        en = noms.get(k) or {}
        n["nom_en"] = en.get("nom", "")
        n["elements_en"] = en.get("elements", [])
        n["_mots"] = pc.mots(" ".join([n["nom"], n["nom_en"]] + n["elements"] + n["elements_en"]))
        n["_tri"] = trigrammes(n["nom"] + " " + n["nom_en"])
    return C


def trouver(C: dict, nom: str) -> list[dict]:
    q = pc.mots(nom)
    sc = []
    for k, n in C["noeuds"].items():
        s = len(q & n["_mots"]) + (2 if pc.norm(nom).strip() and pc.norm(nom).strip() in pc.norm(n["nom"] + " " + n["nom_en"]) else 0)
        if s:
            sc.append((-s, k))
    if not sc:                                           # jamais vide : les plus proches par trigrammes
        tq = trigrammes(nom)
        sc = sorted((-len(tq & n["_tri"]) / (len(tq | n["_tri"]) or 1), k) for k, n in C["noeuds"].items())
    return [{"id": k, "nom": C["noeuds"][k]["nom"], "nom_en": C["noeuds"][k]["nom_en"], "fiche": C["noeuds"][k]["fiche"],
             "liens": len(C["adj"].get(k, []))} for _, k in sorted(sc)[:10]]


def outil(C: dict, nom: str, a: str, b: str | None):
    if nom == "trouver":
        return trouver(C, a), set()
    return pc.outil(C, nom, a, b)


def bras_a1(M, C: dict, q: dict) -> dict:
    amorce = trouver(C, q["question"])
    msg = [{"role": "user", "content": pc.CONSIGNE.format(q=pc.entree(q)) + pc.OUTILS +
            "\nYou MUST consult the map (developper or relier at least once) before giving PROBABILITE."
            "\nMap nodes matching the question title (from trouver): " + json.dumps(amorce, ensure_ascii=False)}]
    vus, appels, journal, rappels = set(), 0, [], 0
    while True:
        t = M(msg)
        msg.append({"role": "assistant", "content": t})
        m = pc.RX_OUTIL.search(t)
        if m and appels < pc.MAX_OUTILS and pc.proba(t) is None:
            appels += 1
            res, ids = outil(C, m.group(1), m.group(2), m.group(3))
            vus |= ids
            journal.append(m.group(1))
            msg.append({"role": "user", "content": "RESULTAT: " + json.dumps(res, ensure_ascii=False)[:12000]})
            continue
        if not any(o in ("developper", "relier") for o in journal) and rappels < pc2.RAPPELS and appels < pc.MAX_OUTILS:
            rappels += 1
            msg.append({"role": "user", "content": pc2.OBLIGE})
            continue
        p, cites = pc.proba(t), pc.chaine(t)
        if p is None:
            msg.append({"role": "user", "content": "No more tools. Give your final answer now:\nPROBABILITE: <0-1>\nCHAINE: <ids>"})
            t = M(msg)
            msg.append({"role": "assistant", "content": t})
            p, cites = pc.proba(t), pc.chaine(t)
        break
    ok, relance = pc.porte(cites, vus), False
    if p is not None and not ok:
        relance = True
        msg.append({"role": "user", "content": "Your CHAINE must cite at least one relation id that the tools actually "
                                               "returned. Answer again with PROBABILITE and CHAINE."})
        t = M(msg)
        p2, c2 = pc.proba(t), pc.chaine(t)
        if p2 is not None:
            p, cites = p2, c2
        ok = pc.porte(cites, vus)
    return {"p": p, "porte": ok, "relance": relance, "appels": appels, "outils": journal, "rappels": rappels,
            "parcouru": any(o in ("developper", "relier") for o in journal), "chaine": cites}


# ---------------------------------------------------------------- coût et tirage
COUT_TRADUCTION = 23 * (3000 * pc.PRIX_E + 3000 * pc.PRIX_S)


def estimer_cout(q: dict) -> float:
    n = len(pc.CONSIGNE.format(q=pc.entree(q))) / 4 + len(pc.OUTILS) / 4
    a0 = n * pc.PRIX_E + 600 * pc.PRIX_S
    a1 = sum((n + 1000 + 3000 * i) * pc.PRIX_E + 500 * pc.PRIX_S for i in range(6))   # un appel de plus (amorce)
    return a0 + a1


def tirage(Q: list[dict]) -> tuple[list[dict], float]:
    import random
    rng = random.Random(pc.GRAINE)
    groupes = {t: [q for q in Q if q["type"] == t] for t in ("marche", "serie")}
    for g in groupes.values():
        rng.shuffle(g)
    plafond = pc.PLAFOND - COUT_TRADUCTION
    total = sum(estimer_cout(q) for q in Q)
    if total <= plafond:
        return Q[:], total
    part = plafond / total
    ch = []
    for g in groupes.values():
        ch += g[:int(len(g) * part)]
    return ch, sum(estimer_cout(q) for q in ch)


def empreinte() -> str:
    h = hashlib.sha256(pc.empreinte().encode())
    h.update(NOMS.read_bytes() if NOMS.exists() else b"")
    return h.hexdigest()


# ---------------------------------------------------------------- étape 2 : la passe
def principal() -> dict:
    t0 = time.time()
    cle = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
    if not cle:
        sys.exit("clé OVH absente")
    noms = json.loads(NOMS.read_text(encoding="utf-8"))
    emp0 = empreinte()
    C = preparer(pc.charger_carte(), noms)
    Q = pc2.questions()
    choisies, cout = tirage(Q)
    print(f"questions : {len(Q)} résolues, {len(choisies)} jouées (coût estimé {cout:.2f} $) ; noms anglais : {len(noms)}")
    M = pc.Modele(cle)

    def jouer(q):
        try:
            a0 = pc.bras_a0(M, q)
        except Exception as e:
            a0 = {"p": None, "erreur": type(e).__name__}
        try:
            a1 = bras_a1(M, C, q)
        except Exception as e:
            a1 = {"p": None, "erreur": type(e).__name__}
        return q, a0, a1

    lignes = []
    with ThreadPoolExecutor(pc.PARALLELE) as ex:
        for i, (q, a0, a1) in enumerate(ex.map(jouer, choisies), 1):
            lignes.append({"cle": q["cle"], "source": q["source"], "type": q["type"], "y": q["_y"], "A0": a0, "A1": a1})
            if i % 100 == 0:
                print(f"{i}/{len(choisies)} jouées")
    with JOURNAL.open("w", encoding="utf-8") as f:
        for l in lignes:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    garde = [l for l in lignes if l["A0"].get("p") is not None and l["A1"].get("p") is not None]
    retraits = len(lignes) - len(garde)
    outils = {o for l in lignes for o in l["A1"].get("outils", [])}
    part = float(np.mean([bool(l["A1"].get("parcouru")) for l in garde])) if garde else 0.0
    controles = {
        "1_entrees": pc.controle_entrees(choisies),
        "2_outils": {"outils_vus": sorted(outils), "passe": outils <= {"trouver", "developper", "relier"}},
        "3_memes_questions": {"jouees": len(lignes), "retraits": retraits,
                              "passe": len(lignes) > 0 and retraits <= 0.10 * len(lignes)},
        "4_carte_figee": {"empreinte_debut": emp0, "empreinte_fin": empreinte(), "passe": emp0 == empreinte()},
        "5_traitement_applique": {"part_parcours": round(part, 3), "passe": part >= 0.80},
    }
    valide = all(c["passe"] for c in controles.values())
    res = {"preenregistrement": "preenregistrements/parcours-carte-3.md", "modele": pc.MODELE,
           "noms_anglais": len(noms), "questions_resolues": len(Q), "questions_jouees": len(lignes),
           "cout_estime": round(cout + COUT_TRADUCTION, 3), "jetons_passe": M.jetons,
           "cout_reel_passe": round(M.jetons[0] * pc.PRIX_E + M.jetons[1] * pc.PRIX_S, 3),
           "controles": controles, "passe_valide": valide}
    if valide:
        d = np.array([pc.brier(l["A1"]["p"], l["y"]) - pc.brier(l["A0"]["p"], l["y"]) for l in garde])
        rg = np.random.default_rng(pc.GRAINE)
        t = np.array([d[rg.integers(0, len(d), len(d))].mean() for _ in range(pc.TIRAGES)])
        lo, hi = float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5))
        res.update({"n": len(garde), "brier_A0": float(np.mean([pc.brier(l["A0"]["p"], l["y"]) for l in garde])),
                    "brier_A1": float(np.mean([pc.brier(l["A1"]["p"], l["y"]) for l in garde])),
                    "delta": float(d.mean()), "ic": [lo, hi], "gagne": bool(d.mean() < 0 and hi < 0),
                    "porte_passee": round(float(np.mean([bool(l["A1"].get("porte")) for l in garde])), 3),
                    "appels_moyens": round(float(np.mean([l["A1"].get("appels", 0) for l in garde])), 2)})
        res["verdict"] = "A1 gagne" if res["gagne"] else "A1 ne gagne pas"
        par = collections.defaultdict(list)
        for l, x in zip(garde, d):
            par[l["source"]].append(x)
        res["detail_par_source_hors_verdict"] = {s: {"n": len(v), "delta": round(float(np.mean(v)), 4)}
                                                 for s, v in sorted(par.items())}
    else:
        res["verdict"] = "passe non valide : contrôle d'intégrité échoué, rien n'est conclu"
    res["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    if sys.argv[1:] == ["traduire"]:
        cle = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
        if not cle:
            sys.exit("clé OVH absente")
        M = pc.Modele(cle)
        noms = traduire(M)
        NOMS.write_text(json.dumps(noms, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"noms anglais : {len(noms)} compartiments ; jetons {M.jetons}")
        sys.exit(0 if noms else 1)
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
