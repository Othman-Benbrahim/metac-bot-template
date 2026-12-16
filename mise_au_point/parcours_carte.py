"""Essai préenregistré « parcours de la carte façon Prospector » (preenregistrements/parcours-carte.md, validé par
l'auteur le 2026-12-16 à 13 h 40 ; précisions techniques écrites avant tout appel). UNE seule passe.

A0 : le modèle et la question seule. A1 : le même modèle avec trois outils sur la carte (trouver, developper, relier)
et une chaîne de relations citée, vérifiée par la porte. Questions de marché ForecastBench résolues (aucune donnée
Metaculus, jamais la cote). Score de Brier. Contrôles d'intégrité passés automatiquement.

    OVH_AI_ENDPOINTS_ACCESS_TOKEN=… uv run python mise_au_point/parcours_carte.py
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import os
import random
import re
import sys
import time
import unicodedata
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import yaml

RACINE = Path(__file__).resolve().parent.parent
FB = RACINE / "registre" / "forecastbench"
SORTIE = RACINE / "registre" / "parcours-carte.json"
JOURNAL = RACINE / "registre" / "parcours-carte-episodes.jsonl"
SOURCES = ("polymarket", "kalshi", "manifold", "infer")
CHAMPS = ("question", "resolution_criteria", "background", "freeze_datetime", "resolution_date")   # liste fermée
GRAINE, TIRAGES, PLAFOND = 20261216, 2000, 3.0
PRIX_E, PRIX_S = 0.09e-6, 0.47e-6
MODELE, MAX_OUTILS, PARALLELE = "gpt-oss-120b", 8, 6
BASE = (os.environ.get("OVH_AI_ENDPOINTS_BASE") or "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1").rstrip("/")


def norm(s: str) -> str:
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()


def mots(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", norm(s)) if len(w) >= 4}


# ---------------------------------------------------------------- carte
def charger_carte(dossier: Path = RACINE / "ecosystemes") -> dict:
    noeuds, aretes = {}, {}
    for f in sorted(dossier.glob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        if not isinstance(d, dict) or not d.get("compartiments"):
            continue
        th = d.get("theme") or f.stem
        for c in d["compartiments"]:
            if isinstance(c, dict) and c.get("id"):
                noeuds[f"{th}:{c['id']}"] = {"nom": str(c.get("nom", c["id"])), "fiche": str(d.get("nom", th)),
                                             "elements": [str(e) for e in (c.get("elements") or []) if isinstance(e, str)]}
        glob_id = lambda x: x if ":" in str(x) else f"{th}:{x}"     # noqa: E731
        for i, r in enumerate(d.get("relations") or []):
            if isinstance(r, dict) and r.get("de") and r.get("vers"):
                aretes[f"{th}#r{i}"] = {"de": glob_id(r["de"]), "vers": glob_id(r["vers"]), "effet": r.get("effet"),
                                        "delai": r.get("delai"), "force": r.get("force"), "coupure": r.get("coupure"),
                                        "texte": r.get("texte")}
        for i, p in enumerate(d.get("ponts") or []):
            de = p.get("depuis") or p.get("de") if isinstance(p, dict) else None
            if de and p.get("vers"):
                aretes[f"{th}#p{i}"] = {"de": glob_id(de), "vers": glob_id(p["vers"]), "nature": p.get("nature"),
                                        "type": p.get("type") or p.get("canal")}
    adj: dict[str, list[str]] = {}
    for k, a in aretes.items():
        adj.setdefault(a["de"], []).append(k)
        adj.setdefault(a["vers"], []).append(k)
    vocab = set()
    for n in noeuds.values():
        for t in [n["nom"]] + n["elements"]:
            vocab |= mots(t)
    return {"noeuds": noeuds, "aretes": aretes, "adj": adj, "vocab": vocab}


def empreinte(dossier: Path = RACINE / "ecosystemes") -> str:
    h = hashlib.sha256()
    for f in sorted(dossier.glob("*.yaml")):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def trouver(C: dict, nom: str) -> list[dict]:
    q = mots(nom) or {norm(nom).strip()}
    sc = []
    for k, n in C["noeuds"].items():
        m = mots(n["nom"] + " " + " ".join(n["elements"]))
        s = len(q & m) + (2 if norm(nom).strip() in norm(n["nom"]) else 0)
        if s:
            sc.append((-s, k))
    return [{"id": k, "nom": C["noeuds"][k]["nom"], "fiche": C["noeuds"][k]["fiche"],
             "liens": len(C["adj"].get(k, []))} for _, k in sorted(sc)[:10]]


def developper(C: dict, noeud: str) -> list[dict]:
    return [dict(id=k, **{x: v for x, v in C["aretes"][k].items() if v is not None}) for k in C["adj"].get(noeud, [])[:40]]


def relier(C: dict, a: str, b: str, max_pas: int = 4) -> list[list[dict]]:
    """Jusqu'à 3 plus courts chemins de a à b (au plus max_pas relations), parcours en largeur borné."""
    if a not in C["adj"] or b not in C["adj"]:
        return []
    chemins, file, etapes = [], deque([(a, [], {a})]), 0
    while file and len(chemins) < 3 and etapes < 50000:
        n, ch, vus = file.popleft()
        etapes += 1
        if chemins and len(ch) >= len(chemins[0]):
            continue                                    # seulement les plus courts
        if len(ch) >= max_pas:
            continue
        for k in C["adj"].get(n, []):
            e = C["aretes"][k]
            m = e["vers"] if e["de"] == n else e["de"]
            if m == b:
                chemins.append(ch + [k])
                if len(chemins) >= 3:
                    break
            elif m not in vus:
                file.append((m, ch + [k], vus | {m}))
    return [[dict(id=k, **{x: v for x, v in C["aretes"][k].items() if v is not None}) for k in ch] for ch in chemins]


# ---------------------------------------------------------------- questions
def questions() -> list[dict]:
    qs = {}
    for f in sorted(glob.glob(str(FB / "questions-*.jsonl.gz"))):
        for l in gzip.open(f, "rt", encoding="utf-8"):
            q = json.loads(l)
            if q.get("source") in SOURCES:
                qs.setdefault((q["source"], q["id"]), q)
    res = {}
    for f in sorted(glob.glob(str(FB / "resolutions-*.jsonl.gz"))):
        for l in gzip.open(f, "rt", encoding="utf-8"):
            r = json.loads(l)
            if r.get("source") in SOURCES and r.get("resolved") and r.get("resolved_to") in (0, 1, 0.0, 1.0):
                res[(r["source"], r["id"])] = r
    out = []
    for k in sorted(set(qs) & set(res)):
        q, r = qs[k], res[k]
        out.append({"cle": f"{k[0]}:{k[1]}", "source": k[0], "question": q.get("question") or "",
                    "resolution_criteria": q.get("resolution_criteria") or "", "background": q.get("background") or "",
                    "freeze_datetime": q.get("freeze_datetime") or "", "resolution_date": r.get("resolution_date") or "",
                    "_y": int(float(r["resolved_to"]))})
    return out


def entree(q: dict) -> str:
    """Seuls les champs de la liste fermée entrent dans la consigne (contrôle 1)."""
    return "\n".join(f"{c}: {str(q[c])[:4000]}" for c in CHAMPS if q.get(c))


CONSIGNE = ("You are a careful forecaster. Estimate the probability that the following question resolves YES. "
            "You have no web access. Today is the freeze date given below.\n\n{q}\n\n")
FIN_A0 = "End your answer with one line: PROBABILITE: <number between 0 and 1>"
OUTILS = ("You can consult a causal map of the world (written in French) through tools. Write exactly one tool call "
          "per message, alone on a line, then stop and wait for the result:\n"
          "OUTIL: trouver(\"<words>\")   -> up to 10 map nodes (compartments) matching the words\n"
          "OUTIL: developper(\"<node id>\")  -> up to 40 relations touching that node (id, from, to, sign, delay, mechanism)\n"
          "OUTIL: relier(\"<node id>\", \"<node id>\")  -> up to 3 shortest paths between two nodes\n"
          "You may make at most 8 tool calls. When done, answer with two lines:\n"
          "PROBABILITE: <number between 0 and 1>\nCHAINE: <comma-separated relation ids you relied on, as returned by the tools>")
RX_OUTIL = re.compile(r'OUTIL:\s*(trouver|developper|relier)\(\s*"([^"]*)"\s*(?:,\s*"([^"]*)"\s*)?\)')
RX_P = re.compile(r"PROBABILITE:\s*([0-9]*\.?[0-9]+)")
RX_CH = re.compile(r"CHAINE:\s*(.+)")


def proba(txt: str) -> float | None:
    m = RX_P.findall(txt or "")
    if not m:
        return None
    v = float(m[-1])
    return v if 0 <= v <= 1 else None


def chaine(txt: str) -> list[str]:
    m = RX_CH.findall(txt or "")
    return [x.strip() for x in re.split(r"[,\s]+", m[-1]) if x.strip()] if m else []


def porte(cites: list[str], vus: set[str]) -> bool:
    return bool(cites) and all(c in vus for c in cites)


def outil(C: dict, nom: str, a: str, b: str | None) -> tuple[object, set[str]]:
    if nom == "trouver":
        return trouver(C, a), set()
    if nom == "developper":
        r = developper(C, a)
        return r, {x["id"] for x in r}
    r = relier(C, a, b or "")
    return r, {x["id"] for ch in r for x in ch}


# ---------------------------------------------------------------- modèle
class Modele:
    def __init__(self, cle: str):
        self.c = httpx.Client(timeout=180, headers={"Authorization": f"Bearer {cle}"})
        self.jetons = [0, 0]

    def __call__(self, messages: list[dict]) -> str:
        for essai in range(3):
            try:
                r = self.c.post(BASE + "/chat/completions", json={
                    "model": MODELE, "messages": messages, "temperature": 0, "max_tokens": 2500,
                    "reasoning_effort": "low"})
                r.raise_for_status()
                js = r.json()
                u = js.get("usage") or {}
                self.jetons[0] += u.get("prompt_tokens", 0)
                self.jetons[1] += u.get("completion_tokens", 0)
                return js["choices"][0]["message"].get("content") or ""
            except Exception:
                if essai == 2:
                    raise
                time.sleep(10 * (essai + 1))
        return ""


def bras_a0(M, q: dict) -> dict:
    msg = [{"role": "user", "content": CONSIGNE.format(q=entree(q)) + FIN_A0}]
    t = M(msg)
    p = proba(t)
    if p is None:
        msg += [{"role": "assistant", "content": t}, {"role": "user", "content": FIN_A0}]
        p = proba(M(msg))
    return {"p": p}


def bras_a1(M, C: dict, q: dict) -> dict:
    msg = [{"role": "user", "content": CONSIGNE.format(q=entree(q)) + OUTILS}]
    vus, appels, journal = set(), 0, []
    p, cites = None, []
    while True:
        t = M(msg)
        msg.append({"role": "assistant", "content": t})
        m = RX_OUTIL.search(t)
        if m and appels < MAX_OUTILS and proba(t) is None:
            appels += 1
            res, ids = outil(C, m.group(1), m.group(2), m.group(3))
            vus |= ids
            journal.append(m.group(1))
            msg.append({"role": "user", "content": "RESULTAT: " + json.dumps(res, ensure_ascii=False)[:12000]})
            continue
        p, cites = proba(t), chaine(t)
        if p is None:
            msg.append({"role": "user", "content": "No more tools. Give your final answer now:\nPROBABILITE: <0-1>\nCHAINE: <ids>"})
            t = M(msg)
            msg.append({"role": "assistant", "content": t})
            p, cites = proba(t), chaine(t)
        break
    ok = porte(cites, vus)
    relance = False
    if p is not None and not ok:
        relance = True
        msg.append({"role": "user", "content": "Your CHAINE must cite at least one relation id that the tools actually "
                                               "returned. Answer again with PROBABILITE and CHAINE."})
        t = M(msg)
        p2, c2 = proba(t), chaine(t)
        if p2 is not None:
            p, cites = p2, c2
        ok = porte(cites, vus)
    return {"p": p, "porte": ok, "relance": relance, "appels": appels, "outils": journal, "chaine": cites}


# ---------------------------------------------------------------- mesure
def brier(p: float, y: int) -> float:
    p = min(0.99, max(0.01, p))
    return (p - y) ** 2


def estimer_cout(q: dict) -> float:
    n = len(CONSIGNE.format(q=entree(q))) / 4
    a0 = n * PRIX_E + 1500 * PRIX_S
    a1 = sum((n + len(OUTILS) / 4 + 2500 * i) * PRIX_E + 800 * PRIX_S for i in range(MAX_OUTILS + 1))
    return a0 + a1


def principal() -> dict:
    t0 = time.time()
    cle = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
    if not cle:
        sys.exit("clé OVH absente")
    emp0 = empreinte()
    C = charger_carte()
    Q = questions()
    retenues = [q for q in Q if C["vocab"] & mots(q["question"])]
    rng = random.Random(GRAINE)
    ordre = retenues[:]
    rng.shuffle(ordre)
    choisies, cout = [], 0.0
    for q in ordre:
        c = estimer_cout(q)
        if cout + c > PLAFOND:
            break
        choisies.append(q)
        cout += c
    print(f"questions : {len(Q)} résolues, {len(retenues)} retenues, {len(choisies)} jouées (coût estimé {cout:.2f} $)")
    M = Modele(cle)

    def jouer(q):
        try:
            a0 = bras_a0(M, q)
        except Exception as e:
            a0 = {"p": None, "erreur": type(e).__name__}
        try:
            a1 = bras_a1(M, C, q)
        except Exception as e:
            a1 = {"p": None, "erreur": type(e).__name__}
        return q, a0, a1

    lignes = []
    with ThreadPoolExecutor(PARALLELE) as ex:
        for i, (q, a0, a1) in enumerate(ex.map(jouer, choisies), 1):
            lignes.append({"cle": q["cle"], "y": q["_y"], "A0": a0, "A1": a1})
            if i % 25 == 0:
                print(f"{i}/{len(choisies)} jouées")
    with JOURNAL.open("w", encoding="utf-8") as f:
        for l in lignes:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    garde = [l for l in lignes if l["A0"].get("p") is not None and l["A1"].get("p") is not None]
    retraits = len(lignes) - len(garde)
    # contrôles
    c1 = controle_entrees(choisies)
    c2 = {"outils_vus": sorted({o for l in lignes for o in l["A1"].get("outils", [])}),
          "passe": {o for l in lignes for o in l["A1"].get("outils", [])} <= {"trouver", "developper", "relier"}}
    c3 = {"jouees": len(lignes), "retraits": retraits, "passe": len(lignes) > 0 and retraits <= 0.10 * len(lignes)}
    c4 = {"empreinte_debut": emp0, "empreinte_fin": empreinte(), "passe": emp0 == empreinte()}
    controles = {"1_entrees": c1, "2_outils": c2, "3_memes_questions": c3, "4_carte_figee": c4}
    valide = all(c["passe"] for c in controles.values())
    cout_reel = M.jetons[0] * PRIX_E + M.jetons[1] * PRIX_S
    res = {"preenregistrement": "preenregistrements/parcours-carte.md", "modele": MODELE, "questions_resolues": len(Q),
           "questions_retenues": len(retenues), "questions_jouees": len(lignes), "cout_estime": round(cout, 3),
           "jetons": M.jetons, "cout_reel": round(cout_reel, 3), "controles": controles, "passe_valide": valide}
    if valide:
        d = np.array([brier(l["A1"]["p"], l["y"]) - brier(l["A0"]["p"], l["y"]) for l in garde])
        rg = np.random.default_rng(GRAINE)
        t = np.array([d[rg.integers(0, len(d), len(d))].mean() for _ in range(TIRAGES)])
        lo, hi = float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5))
        res.update({"n": len(garde), "brier_A0": float(np.mean([brier(l["A0"]["p"], l["y"]) for l in garde])),
                    "brier_A1": float(np.mean([brier(l["A1"]["p"], l["y"]) for l in garde])),
                    "delta": float(d.mean()), "ic": [lo, hi], "gagne": bool(d.mean() < 0 and hi < 0),
                    "porte_passee": round(float(np.mean([bool(l["A1"].get("porte")) for l in garde])), 3),
                    "appels_moyens": round(float(np.mean([l["A1"].get("appels", 0) for l in garde])), 2)})
        res["verdict"] = "A1 gagne" if res["gagne"] else "A1 ne gagne pas"
    else:
        res["verdict"] = "passe non valide : contrôle d'intégrité échoué, rien n'est conclu"
    res["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return res


def controle_entrees(Q: list[dict]) -> dict:
    mauvais = 0
    for q in Q:
        e = entree(q)
        if "_y" in e or "resolved_to" in e or "freeze_datetime_value" in e or "market" in e.split(":")[0]:
            mauvais += 1
    return {"consignes_suspectes": mauvais, "champs": list(CHAMPS), "passe": mauvais == 0}


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
