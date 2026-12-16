"""Second essai préenregistré : parcours OBLIGATOIRE de la carte (preenregistrements/parcours-carte-2.md, validé par
l'auteur le 2026-12-16 à 14 h 03). UNE seule passe. Reprend les outils, la porte et le modèle du premier essai
(parcours_carte.py).

    OVH_AI_ENDPOINTS_ACCESS_TOKEN=… uv run python mise_au_point/parcours_carte_2.py
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parcours_carte as pc  # noqa: E402

RACINE = pc.RACINE
SORTIE = RACINE / "registre" / "parcours-carte-2.json"
JOURNAL = RACINE / "registre" / "parcours-carte-2-episodes.jsonl"
MARCHE = ("polymarket", "kalshi", "manifold", "infer")
SERIES = ("acled", "fred", "yfinance", "dbnomics", "wikipedia")
RAPPELS = 2


def questions() -> list[dict]:
    """Appariement tour par tour (questions-D et resolutions-D) ; une fois par question, au premier tour.
    Marché : issue finale ; séries : première date de résolution résolue."""
    out = {}
    for fq in sorted(glob.glob(str(pc.FB / "questions-*.jsonl.gz"))):
        d = fq.split("questions-")[1][:10]
        fr = pc.FB / f"resolutions-{d}.jsonl.gz"
        if not fr.exists():
            continue
        qs = {}
        for l in gzip.open(fq, "rt", encoding="utf-8"):
            q = json.loads(l)
            if q.get("source") in MARCHE + SERIES:
                qs[(q["source"], q["id"])] = q
        rs = collections.defaultdict(list)
        for l in gzip.open(fr, "rt", encoding="utf-8"):
            r = json.loads(l)
            if r.get("source") in MARCHE + SERIES and r.get("resolved") and r.get("resolved_to") in (0, 1, 0.0, 1.0):
                rs[(r["source"], r["id"])].append(r)
        for k, q in qs.items():
            if k in out or k not in rs:
                continue
            r = rs[k][-1] if k[0] in MARCHE else min(rs[k], key=lambda x: x.get("resolution_date") or "")
            out[k] = {"cle": f"{k[0]}:{k[1]}", "source": k[0], "type": "marche" if k[0] in MARCHE else "serie",
                      "question": q.get("question") or "", "resolution_criteria": q.get("resolution_criteria") or "",
                      "background": q.get("background") or "", "freeze_datetime": q.get("freeze_datetime") or "",
                      "resolution_date": r.get("resolution_date") or "", "_y": int(float(r["resolved_to"]))}
    return [out[k] for k in sorted(out)]


OBLIGE = ("You must consult the map before answering: call developper or relier on at least one node (use trouver "
          "first to find node ids). Make a tool call now.")


def bras_a1(M, C: dict, q: dict) -> dict:
    msg = [{"role": "user", "content": pc.CONSIGNE.format(q=pc.entree(q)) + pc.OUTILS +
            "\nYou MUST consult the map (developper or relier at least once) before giving PROBABILITE."}]
    vus, appels, journal, rappels = set(), 0, [], 0
    p, cites = None, []
    while True:
        t = M(msg)
        msg.append({"role": "assistant", "content": t})
        m = pc.RX_OUTIL.search(t)
        if m and appels < pc.MAX_OUTILS and pc.proba(t) is None:
            appels += 1
            res, ids = pc.outil(C, m.group(1), m.group(2), m.group(3))
            vus |= ids
            journal.append(m.group(1))
            msg.append({"role": "user", "content": "RESULTAT: " + json.dumps(res, ensure_ascii=False)[:12000]})
            continue
        parcouru = any(o in ("developper", "relier") for o in journal)
        if not parcouru and rappels < RAPPELS and appels < pc.MAX_OUTILS:
            rappels += 1
            msg.append({"role": "user", "content": OBLIGE})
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


def estimer_cout(q: dict) -> float:
    n = len(pc.CONSIGNE.format(q=pc.entree(q))) / 4 + len(pc.OUTILS) / 4
    a0 = n * pc.PRIX_E + 600 * pc.PRIX_S
    a1 = sum((n + 3000 * i) * pc.PRIX_E + 500 * pc.PRIX_S for i in range(5))
    return a0 + a1


def tirage(Q: list[dict]) -> tuple[list[dict], float]:
    """Plus grand N sous le plafond, même proportion de marché et de séries, graine fixe."""
    rng = random.Random(pc.GRAINE)
    groupes = {t: [q for q in Q if q["type"] == t] for t in ("marche", "serie")}
    for g in groupes.values():
        rng.shuffle(g)
    total = sum(estimer_cout(q) for q in Q)
    if total <= pc.PLAFOND:
        return Q[:], total
    part = pc.PLAFOND / total
    choisies = []
    for g in groupes.values():
        choisies += g[:int(len(g) * part)]
    return choisies, sum(estimer_cout(q) for q in choisies)


def principal() -> dict:
    t0 = time.time()
    cle = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
    if not cle:
        sys.exit("clé OVH absente")
    emp0 = pc.empreinte()
    C = pc.charger_carte()
    Q = questions()
    choisies, cout = tirage(Q)
    print(f"questions : {len(Q)} résolues ({sum(q['type'] == 'marche' for q in Q)} de marché), "
          f"{len(choisies)} jouées (coût estimé {cout:.2f} $)")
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
    part_parcours = float(np.mean([bool(l["A1"].get("parcouru")) for l in garde])) if garde else 0.0
    controles = {
        "1_entrees": pc.controle_entrees(choisies),
        "2_outils": {"outils_vus": sorted(outils), "passe": outils <= {"trouver", "developper", "relier"}},
        "3_memes_questions": {"jouees": len(lignes), "retraits": retraits,
                              "passe": len(lignes) > 0 and retraits <= 0.10 * len(lignes)},
        "4_carte_figee": {"empreinte_debut": emp0, "empreinte_fin": pc.empreinte(), "passe": emp0 == pc.empreinte()},
        "5_traitement_applique": {"part_parcours": round(part_parcours, 3), "passe": part_parcours >= 0.80},
    }
    valide = all(c["passe"] for c in controles.values())
    res = {"preenregistrement": "preenregistrements/parcours-carte-2.md", "modele": pc.MODELE,
           "questions_resolues": len(Q), "questions_jouees": len(lignes), "cout_estime": round(cout, 3),
           "jetons": M.jetons, "cout_reel": round(M.jetons[0] * pc.PRIX_E + M.jetons[1] * pc.PRIX_S, 3),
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
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
