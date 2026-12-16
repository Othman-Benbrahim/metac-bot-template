"""Essai préenregistré « volatilité asymétrique » (preenregistrements/volatilite-asymetrique.md, validé par l'auteur le
2026-12-16 à 4 h 00 ; précisions techniques écrites avant tout calcul). UNE seule passe.

A1 : asymétrie des clôtures (NASDAQ, Nikkei, bitcoin, éther ; « à la date » et « atteint avant » aux clôtures).
A2 : asymétrie de séance (bitcoin, éther, litecoin, bitcoin cash ; « atteint avant » au plus haut / plus bas).
Contrôles d'intégrité 1 à 4 passés automatiquement, publiés avec le résultat.

    uv run python mise_au_point/volatilite_asymetrique.py
"""
from __future__ import annotations

import bisect
import csv
import functools
import io
import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "mise_au_point"))
import seuils_prix as sp  # noqa: E402
import marches_largeur as ml  # noqa: E402
import marches_seance as ms  # noqa: E402

GRAINE, TIRAGES, FENETRE = 20261216, 2000, 126
DEBUT_A1, CONTEXTE = "2023-01-02", 512
DEBUT_A2 = "2023-01-01"
COMMIT_CONTROLE = "07f1854263639c23906d20daa28c43a90455d804"
ACTIFS_A1 = ("NASDAQCOM", "NIKKEI225", "CBBTCUSD", "CBETHUSD")
SORTIE = RACINE / "registre" / "volatilite-asymetrique.json"

# ---------------------------------------------------------------- facteur appliqué à la volatilité (bras)
FACTEUR = [1.0]
_date, _touche = sp.p_a_la_date, sp.p_atteint_avant


def _p_date(s0, k, sigma, t, au_dessus=True, nu=None):
    return _date(s0, k, sigma * FACTEUR[0], t, au_dessus, nu)


def _p_touche(s0, k, sigma, t, nu=None, jours_par_an=None):
    return _touche(s0, k, sigma * FACTEUR[0], t, nu, jours_par_an)


sp.p_a_la_date, sp.p_atteint_avant = _p_date, _p_touche


def facteurs(r: np.ndarray) -> tuple[float, float]:
    """(s+/s̄, s−/s̄) sur des rendements (ou excursions signées : + pour le haut, − pour le bas)."""
    pos, neg = r[r > 0], -r[r < 0]
    sp_ = math.sqrt(float(np.mean(pos ** 2))) if len(pos) else 0.0
    sn_ = math.sqrt(float(np.mean(neg ** 2))) if len(neg) else 0.0
    sb = math.sqrt((sp_ ** 2 + sn_ ** 2) / 2)
    return (sp_ / sb, sn_ / sb) if sb > 0 else (1.0, 1.0)


# ---------------------------------------------------------------- données A1
def lire_csv(texte: str, nom: str) -> list[tuple[str, float]]:
    pts = {}
    for r in csv.DictReader(io.StringIO(texte)):
        if r["serie"] == nom and r["valeur"] not in ("", ".") and float(r["valeur"]) > 0:
            pts[r["jour"]] = float(r["valeur"])
    return sorted(pts.items())


def fichier(chemin: str, commit: str | None) -> str:
    if commit is None:
        return (RACINE / chemin).read_text(encoding="utf-8")
    return subprocess.run(["git", "-C", str(RACINE), "show", f"{commit}:{chemin}"], capture_output=True, text=True,
                          check=True).stdout


def jeu_a1(commit: str | None = None) -> dict:
    fred, hum = fichier("registre/fred.csv", commit), fichier("registre/humeur-indices.csv", commit)
    out = {}
    for nom in ACTIFS_A1:
        pts = lire_csv(hum if nom == "NIKKEI225" else fred, nom)
        out[nom] = ([j for j, _ in pts], np.array([v for _, v in pts]))
    # la brique lit ses prix par sp.series() : on lui donne exactement le même fichier
    s = defaultdict(list)
    for r in csv.DictReader(io.StringIO(fred)):
        s[r["serie"]].append((r["jour"], float(r["valeur"])))
    for v in s.values():
        v.sort()
    out["_series"] = dict(s)
    return out


_ETAT = sp.etat


def brancher(series: dict) -> None:
    """La brique lit ses prix par sp.series() ; etat mis en cache pour ce jeu de prix seulement (même calcul)."""
    sp.series = lambda: series        # noqa: E731  (estimer → points → series)
    sp.etat = functools.lru_cache(maxsize=None)(_ETAT)


def departs_a1(jours: list[str]) -> list[int]:
    out, vues = [], set()
    for i, j in enumerate(jours):
        if j < DEBUT_A1 or i < CONTEXTE - 1:
            continue
        sem = date.fromisoformat(j).isocalendar()[:2]
        if sem not in vues:
            vues.add(sem)
            out.append(i)
    return out


def p_r_a1(nom, jours, P, i, h, K, haut, forme, fac=1.0) -> float | None:
    FACTEUR[0] = fac
    try:
        jour = (date.fromisoformat(jours[i]) + timedelta(days=1)).isoformat()
        fin = (date.fromisoformat(jours[i]) + timedelta(days=h)).isoformat()
        if nom in sp.ACTIFS:
            e = sp.estimer("", jour, fin, {"actif": nom, "k": K, "type": forme, "au_dessus": haut, "juge": "cloture",
                                           "lu_par": "modele", "echeance": fin})
            return None if e is None else float(e["p"])
        pts = P[max(0, i - 30):i + 1]
        r = np.diff(np.log(pts))
        sigma = float(np.std(r, ddof=1)) * math.sqrt(252)
        t = max(sp.annees(jour, fin), 1 / 365)
        nu = sp.nu_seuil(nom, t)
        p = sp.p_a_la_date(float(P[i]), K, sigma, t, haut, nu) if forme == "date" else \
            sp.p_atteint_avant(float(P[i]), K, sigma, t, nu, 252)
        return min(0.99, max(0.01, p))
    finally:
        FACTEUR[0] = 1.0


def questions_a1(jeu: dict, formes=("date", "touche"), bras=True, seul_depart: dict | None = None) -> list[dict]:
    brancher(jeu["_series"])
    Q = []
    for nom in ACTIFS_A1:
        jours, P = jeu[nom]
        for i in departs_a1(jours):
            if seul_depart and seul_depart.get(nom) != i:
                continue
            r = np.diff(np.log(P[i - FENETRE:i + 1]))
            fp, fn = facteurs(r)
            for h in ml.HORIZONS:
                fin = (date.fromisoformat(jours[i]) + timedelta(days=h)).isoformat()
                if fin > jours[-1]:
                    continue
                j = bisect.bisect_right(jours, fin) - 1
                if j <= i:
                    continue
                for sgn in (1, -1):
                    for x in ml.ECARTS:
                        K = float(P[i]) * (1 + sgn * x)
                        haut = sgn > 0
                        for forme in formes:
                            if forme == "date":
                                y = int(P[j] > K) if haut else int(P[j] < K)
                            else:
                                seg = P[i + 1:j + 1]
                                y = int(seg.max() >= K) if haut else int(seg.min() <= K)
                            pr = p_r_a1(nom, jours, P, i, h, K, haut, forme)
                            if pr is None:
                                continue
                            q = {"grille": "A1", "actif": nom, "depart": jours[i], "mois": jours[i][:7], "h": h,
                                 "x": sgn * x, "forme": forme, "y": y, "R": pr}
                            if bras:
                                q["B"] = p_r_a1(nom, jours, P, i, h, K, haut, forme, fp if haut else fn)
                            Q.append(q)
    return Q


# ---------------------------------------------------------------- A2
def questions_a2(series: dict, seul_depart: dict | None = None) -> list[dict]:
    Q = []
    for prod, d in series.items():
        jours = d["jours"]
        for i in range(ml.CHAUFFE + 1, len(jours), ml.PAS_DEPART):
            dep = jours[i]
            if dep < DEBUT_A2 or i < FENETRE - 1:
                continue
            if seul_depart and seul_depart.get(prod) != i:
                continue
            s_cl, s_pk = ms.vols(d, i)
            sig = s_cl if s_pk > 3 * s_cl else s_pk                     # garde-fou du service
            o = d["ouverture"][i - FENETRE + 1:i + 1]
            u = np.maximum(0, np.log(d["haut"][i - FENETRE + 1:i + 1] / o))      # max(0, ln(H/O)), comme la source
            v = np.maximum(0, np.log(o / d["bas"][i - FENETRE + 1:i + 1]))
            ep, en = math.sqrt(float(np.nanmean(u ** 2))), math.sqrt(float(np.nanmean(v ** 2)))
            eb = math.sqrt((ep ** 2 + en ** 2) / 2)
            fp, fn = (ep / eb, en / eb) if eb > 0 else (1.0, 1.0)
            s0 = float(d["cloture"][i])
            for h in ml.HORIZONS:
                fin = ml.plus(dep, h)
                if fin > jours[-1]:
                    continue
                j = bisect.bisect_right(jours, fin) - 1
                if j <= i:
                    continue
                hmax, bmin = float(d["haut"][i + 1:j + 1].max()), float(d["bas"][i + 1:j + 1].min())
                nu = ms.nu_de(prod, h)
                for sgn in (1, -1):
                    for ec in ml.ECARTS:
                        k = s0 * (1 + sgn * ec)
                        x = math.log(k / s0)
                        y = int(hmax >= k) if sgn > 0 else int(bmin <= k)
                        Q.append({"grille": "A2", "actif": prod, "depart": dep, "mois": dep[:7], "h": h, "x": sgn * ec,
                                  "forme": "touche_seance", "y": y, "R": ms.p_touche(x, sig, h, nu),
                                  "B": ms.p_touche(x, sig * (fp if sgn > 0 else fn), h, nu)})
    return Q


def lire_ohlc() -> dict:
    s = defaultdict(list)
    for r in csv.DictReader((RACINE / "registre" / "coinbase-ohlc.csv").open(encoding="utf-8")):
        try:                                        # mêmes lignes que marches_seance.lire (même grille)
            h, b, c = (float(r[k]) for k in ("haut", "bas", "cloture"))
        except (TypeError, ValueError):
            continue
        try:
            o = float(r["ouverture"])
        except (TypeError, ValueError):
            o = float("nan")
        if h > 0 and b > 0 and c > 0 and h >= b:
            s[r["produit"]].append((r["jour"], o, h, b, c))
    out = {}
    for p, v in s.items():
        if p not in ms.PRODUITS:
            continue
        v.sort()
        out[p] = {"jours": [x[0] for x in v], "ouverture": np.array([x[1] for x in v]),
                  "haut": np.array([x[2] for x in v]), "bas": np.array([x[3] for x in v]),
                  "cloture": np.array([x[4] for x in v])}
    return out


# ---------------------------------------------------------------- mesure
def tirer(Q: list[dict]) -> dict:
    par = defaultdict(lambda: [0.0, 0])
    for q in Q:
        par[q["mois"]][0] += ml.perte(q["B"], q["y"]) - ml.perte(q["R"], q["y"])
        par[q["mois"]][1] += 1
    M = sorted(par)
    S, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
    rng = np.random.default_rng(GRAINE)
    t = np.array([S[ix].sum() / C[ix].sum() for ix in (rng.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
    return {"questions": len(Q), "mois": len(M), "delta": float(S.sum() / C.sum()),
            "ic": [float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5))], "p": float(np.mean(t >= 0)),
            "perte_R": float(np.mean([ml.perte(q["R"], q["y"]) for q in Q])),
            "perte_bras": float(np.mean([ml.perte(q["B"], q["y"]) for q in Q]))}


def holm(ps: dict) -> dict:
    ordre = sorted(ps, key=ps.get)
    m, out, cour = len(ps), {}, 0.0
    for r, k in enumerate(ordre):
        cour = max(cour, min(1.0, (m - r) * ps[k]))
        out[k] = cour
    return out


def detail(Q: list[dict]) -> dict:
    g = defaultdict(list)
    for q in Q:
        g[f"{q['actif']} {q['forme']} {q['h']} j"].append(q)
    return {k: {"n": len(v), "delta": round(float(np.mean([ml.perte(q["B"], q["y"]) - ml.perte(q["R"], q["y"])
                                                            for q in v])), 5)} for k, v in sorted(g.items())}


# ---------------------------------------------------------------- contrôles
def controle_futur(jeu: dict, ohlc: dict, ref1: list[dict], ref2: list[dict]) -> dict:
    rng = np.random.default_rng(GRAINE)
    ecart, n = 0.0, 0
    # A1
    choix = {}
    for nom in ACTIFS_A1:
        D = departs_a1(jeu[nom][0])
        D = [i for i in D if any(q["actif"] == nom and q["depart"] == jeu[nom][0][i] for q in ref1)]
        choix[nom] = int(D[rng.integers(0, len(D))])
    falsifie = {k: v for k, v in jeu.items()}
    series = {k: list(v) for k, v in jeu["_series"].items()}
    for nom in ACTIFS_A1:
        jours, P = jeu[nom]
        i = choix[nom]
        P2 = P.copy()
        P2[i + 1:] *= 1000
        falsifie[nom] = (jours, P2)
        if nom in series:
            lim = jours[i]
            series[nom] = [(j, v * 1000 if j > lim else v) for j, v in series[nom]]
    falsifie["_series"] = series
    Q2 = questions_a1(falsifie, seul_depart=choix)
    ref = {(q["actif"], q["depart"], q["h"], q["x"], q["forme"]): q for q in ref1}
    for q in Q2:
        r = ref[(q["actif"], q["depart"], q["h"], q["x"], q["forme"])]
        ecart = max(ecart, abs(q["R"] - r["R"]), abs(q["B"] - r["B"]))
        n += 1
    # A2
    choix2, oh2 = {}, {}
    for p, d in ohlc.items():
        D = sorted({q["depart"] for q in ref2 if q["actif"] == p})
        dep = D[rng.integers(0, len(D))]
        i = d["jours"].index(dep)
        choix2[p] = i
        oh2[p] = {k: (v if k == "jours" else np.concatenate([v[:i + 1], v[i + 1:] * 1000])) for k, v in d.items()}
    ref = {(q["actif"], q["depart"], q["h"], q["x"]): q for q in ref2}
    brancher(jeu["_series"])
    for q in questions_a2(oh2, seul_depart=choix2):
        r = ref[(q["actif"], q["depart"], q["h"], q["x"])]
        ecart = max(ecart, abs(q["R"] - r["R"]), abs(q["B"] - r["B"]))
        n += 1
    brancher(jeu["_series"])
    return {"questions_recalculees": n, "ecart_max": ecart, "passe": n > 0 and ecart <= 0.001}


def controle_comptes(Q: list[dict]) -> dict:
    manques = sum(1 for q in Q if q.get("B") is None or q.get("R") is None)
    return {"manques": manques, "passe": manques == 0}


def controle_valeurs(Q: list[dict]) -> dict:
    mauvais = sum(1 for q in Q for k in ("R", "B") if not (isinstance(q.get(k), float) and math.isfinite(q[k])
                                                          and 0 <= q[k] <= 1))
    return {"valeurs_invalides": mauvais, "passe": mauvais == 0}


def controle_sanite() -> dict:
    jeu = jeu_a1(COMMIT_CONTROLE)
    Q = questions_a1(jeu, formes=("date",), bras=False)
    perte = float(np.mean([ml.perte(q["R"], q["y"]) for q in Q]))
    return {"questions": len(Q), "perte_R": perte, "attendu": [19200, 0.4406468],
            "passe": len(Q) == 19200 and abs(perte - 0.4406468) <= 0.001}


# ---------------------------------------------------------------- principal
def principal() -> dict:
    t0 = time.time()
    c4 = controle_sanite()
    jeu = jeu_a1()
    Q1 = questions_a1(jeu)
    ohlc = lire_ohlc()
    Q2 = questions_a2(ohlc)
    c1 = controle_futur(jeu, ohlc, Q1, Q2)
    c2 = controle_comptes(Q1 + Q2)
    c3 = controle_valeurs([q for q in Q1 + Q2 if q.get("B") is not None])
    controles = {"1_aucune_donnee_future": c1, "2_memes_questions": c2, "3_valeurs": c3, "4_sanite_R": c4}
    valide = all(c["passe"] for c in controles.values())
    res = {"preenregistrement": "preenregistrements/volatilite-asymetrique.md", "controles": controles,
           "passe_valide": valide}
    if valide:
        b = {"A1": tirer(Q1), "A2": tirer(Q2)}
        ph = holm({k: v["p"] for k, v in b.items()})
        for k, v in b.items():
            v["p_holm"] = ph[k]
            v["gagne"] = v["delta"] < 0 and v["ic"][1] < 0 and ph[k] < 0.05
        res["bras"] = b
        res["verdict"] = {k: ("gagne" if v["gagne"] else "ne bat pas la brique") for k, v in b.items()}
        res["detail_A1"], res["detail_A2"] = detail(Q1), detail(Q2)
    else:
        res["verdict"] = "passe non valide : contrôle d'intégrité échoué, rien n'est conclu"
    res["duree_s"] = round(time.time() - t0)
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1)[:6000])
