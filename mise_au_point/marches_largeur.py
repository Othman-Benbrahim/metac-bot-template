"""Essai préenregistré « marches-largeur » (preenregistrements/marches-largeur.md, validé le 2026-12-10 à 21 h 48).

Questions de seuil fabriquées à partir des cours FRED (registre/fred.csv) : un départ tous les 5 jours de cotation,
horizons 7, 30 et 90 jours civils, seuils ±2, ±5, ±10, ±20 %, deux formes (à la date ; atteint avant). Paramètres
réglés sur les départs de 2015 à 2022 ; épreuve UNIQUE sur les départs de 2023 à aujourd'hui, contre la brique actuelle.
Aucun modèle de langue, aucun coût, aucune cote de marché ni volatilité implicite (le VIX n'est pas lu).

    uv run python mise_au_point/marches_largeur.py            # écrit registre/marches-largeur.json (une seule passe)
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import random
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from scipy import optimize, stats

RACINE = Path(__file__).resolve().parent.parent
FRED = RACINE / "registre" / "fred.csv"
FOMC = RACINE / "ecosystemes" / "fomc-reunions.csv"
SORTIE = RACINE / "registre" / "marches-largeur.json"
ACTIFS = {"SP500": 252, "NASDAQCOM": 252, "DJIA": 252, "CBBTCUSD": 365, "CBETHUSD": 365, "DCOILBRENTEU": 252,
          "DCOILWTICO": 252}
NOMS = {"SP500": "S&P 500", "NASDAQCOM": "Nasdaq", "DJIA": "Dow Jones", "CBBTCUSD": "Bitcoin", "CBETHUSD": "Éther",
        "DCOILBRENTEU": "Brent", "DCOILWTICO": "WTI"}
HORIZONS = (7, 30, 90)
ECARTS = (0.02, 0.05, 0.10, 0.20)
PAS_DEPART = 5
COUPURE = "2023-01-01"
BORNE = 0.001
TIRAGES, GRAINE = 2000, 20261210
BRAS = ("B0", "V1", "V2", "V3", "V4", "V5")
CHAUFFE = 90          # rendements nécessaires avant un départ (V4 lit 90 rendements, B0 en lit 30)


# ---------------------------------------------------------------- données
def lire_cours(f: Path = FRED) -> dict[str, tuple[list[str], np.ndarray]]:
    s = defaultdict(list)
    for r in csv.DictReader(f.open(encoding="utf-8")):
        if r["serie"] in ACTIFS:
            try:
                v = float(r["valeur"])
            except (TypeError, ValueError):
                continue
            if v > 0:
                s[r["serie"]].append((r["jour"], v))
    out = {}
    for k, v in s.items():
        v.sort()
        out[k] = ([j for j, _ in v], np.array([x for _, x in v]))
    return out


def lire_fomc(f: Path = FOMC) -> list[str]:
    return sorted(r["fin"] for r in csv.DictReader(f.open(encoding="utf-8")) if r.get("fin"))


def plus(j: str, n: int) -> str:
    return (date.fromisoformat(j) + timedelta(days=n)).isoformat()


# ---------------------------------------------------------------- modèles
def garch_ajuster(r: np.ndarray) -> tuple[float, float, float]:
    """GARCH(1,1) gaussien par maximum de vraisemblance (ω, α, β), rendements centrés."""
    v0 = float(np.var(r))

    def nll(th):
        w, a, b = th
        if w <= 0 or a < 0 or b < 0 or a + b >= 0.9999:
            return 1e12
        h = np.empty_like(r)
        h[0] = v0
        for i in range(1, len(r)):
            h[i] = w + a * r[i - 1] ** 2 + b * h[i - 1]
        return 0.5 * float(np.sum(np.log(h) + r ** 2 / h))
    best = None
    for a0, b0 in ((0.05, 0.9), (0.1, 0.85), (0.15, 0.8)):
        x0 = (v0 * (1 - a0 - b0), a0, b0)
        res = optimize.minimize(nll, x0, method="Nelder-Mead", options={"maxiter": 4000, "xatol": 1e-10, "fatol": 1e-8})
        if best is None or res.fun < best.fun:
            best = res
    w, a, b = best.x
    return float(w), float(a), float(b)


def garch_filtre(r: np.ndarray, th: tuple[float, float, float], v0: float) -> np.ndarray:
    """h[i] = variance prévue pour le rendement i+1, connue après le rendement i."""
    w, a, b = th
    h = np.empty(len(r))
    prev = v0
    for i in range(len(r)):
        prev = w + a * r[i] ** 2 + b * prev
        h[i] = prev
    return h


def garch_horizon(h1: float, th: tuple[float, float, float], n: int) -> float:
    w, a, b = th
    phi = a + b
    vb = w / (1 - phi)
    if abs(1 - phi) < 1e-12:
        return n * h1
    return n * vb + (h1 - vb) * (1 - phi ** n) / (1 - phi)


def t_unitaire_cdf(z, nu):
    c = math.sqrt((nu - 2) / nu)
    return stats.t.cdf(np.asarray(z) / c, nu)


def nu_ajuster(z: np.ndarray) -> float:
    """Degrés de liberté de la loi de Student à variance 1 qui expliquent le mieux z (grille)."""
    z = z[np.isfinite(z)]
    best, bnu = -np.inf, 30.0
    for nu in np.concatenate([np.arange(2.2, 10, 0.2), np.arange(10, 61, 1.0)]):
        c = math.sqrt((nu - 2) / nu)
        ll = float(np.sum(stats.t.logpdf(z / c, nu) - math.log(c)))
        if ll > best:
            best, bnu = ll, float(nu)
    return bnu


def prob(forme: str, x: float, m: float, s: float, cdf) -> float:
    """Probabilité de l'événement pour un log-rendement R = m + s·Z, Z de fonction de répartition cdf (variance 1).
    x = ln(K/S0) ; forme « date » : du côté du seuil à l'échéance (x>0 : au-dessus ; x<0 : au-dessous) ;
    forme « touche » : seuil atteint avant l'échéance (réflexion)."""
    if forme == "date":
        u = float(cdf((x - m) / s))
        return 1 - u if x > 0 else u
    if m == 0.0 or cdf != stats.norm.cdf:
        p = 2 * (1 - float(cdf(abs(x) / s))) if x > 0 else 2 * float(cdf(-abs(x) / s))
        return min(1.0, p)
    b, mm = (x, m) if x > 0 else (-x, -m)                   # maximum d'un brownien avec dérive (Harrison)
    e = max(-50.0, min(50.0, 2 * mm * b / (s * s)))
    return min(1.0, float(1 - stats.norm.cdf((b - mm) / s) + math.exp(e) * stats.norm.cdf((-b - mm) / s)))


def borne(p: float) -> float:
    return min(1 - BORNE, max(BORNE, p))


def perte(p: float, y: int) -> float:
    p = borne(p)
    return -math.log(p if y else 1 - p)


# ---------------------------------------------------------------- questions
def issues(jours: list[str], s: np.ndarray, i: int, h: int) -> dict | None:
    fin = plus(jours[i], h)
    if fin > jours[-1]:
        return None
    j = bisect.bisect_right(jours, fin) - 1
    if j <= i:
        return None
    chemin = s[i + 1:j + 1]
    return {"fin": fin, "s_fin": float(s[j]), "max": float(chemin.max()), "min": float(chemin.min()), "j": j}


class Actif:
    def __init__(self, nom: str, jours: list[str], s: np.ndarray, fomc: list[str]):
        self.nom, self.jours, self.s, self.N = nom, jours, s, ACTIFS[nom]
        self.r = np.diff(np.log(s))                         # r[k] = rendement du jour k+1
        self.fomc = fomc
        tr = np.array([j < COUPURE for j in jours[1:]])
        rt = self.r[tr]
        self.mu_train = float(rt.mean())
        self.th = garch_ajuster(rt - self.mu_train)
        self.h = garch_filtre(self.r - self.mu_train, self.th, float(np.var(rt)))
        fset = set(fomc)
        jf = np.array([j in fset for j in jours[1:]])
        e = float(np.mean(rt[jf[tr]] ** 2) - np.mean(rt[~jf[tr]] ** 2)) if jf[tr].any() else 0.0
        self.e_fomc = max(0.0, e)
        self.nu2, self.nu5 = {}, {}

    def n_pas(self, h: int) -> int:
        return max(1, round(h * self.N / 365))

    def nb_fomc(self, i: int, fin: str) -> int:
        return bisect.bisect_right(self.fomc, fin) - bisect.bisect_right(self.fomc, self.jours[i])

    def etat(self, i: int, h: int) -> dict:
        """Écarts-types (log, sur l'horizon) et dérive de chaque bras au départ i (cours du jour i connu)."""
        r30 = self.r[i - 30:i]
        sig = float(np.std(r30, ddof=1)) * math.sqrt(self.N)
        s0 = sig * math.sqrt(h / 365)
        n = self.n_pas(h)
        vg = garch_horizon(float(self.h[i - 1]), self.th, n)
        k = self.nb_fomc(i, plus(self.jours[i], h))
        m4 = 0.5 * float(np.mean(self.r[i - 90:i])) * n
        return {"B0": s0, "V1": math.sqrt(vg), "V3": math.sqrt(s0 * s0 + k * self.e_fomc),
                "V5": math.sqrt(vg + k * self.e_fomc), "m4": m4}

    def departs(self):
        for i in range(CHAUFFE + 1, len(self.jours), PAS_DEPART):
            yield i

    def regler_nu(self):
        for h in HORIZONS:
            z2, z5 = [], []
            for i in self.departs():
                if self.jours[i] >= COUPURE:
                    break
                o = issues(self.jours, self.s, i, h)
                if not o or o["fin"] >= COUPURE:
                    continue
                R = math.log(o["s_fin"] / self.s[i])
                e = self.etat(i, h)
                z2.append(R / e["B0"])
                z5.append(R / e["V5"])
            self.nu2[h] = nu_ajuster(np.array(z2))
            self.nu5[h] = nu_ajuster(np.array(z5))

    def probas(self, i: int, h: int, x: float, forme: str, e: dict | None = None) -> dict:
        e = e or self.etat(i, h)
        n2 = self.nu2[h]
        n5 = self.nu5[h]
        c2 = lambda z: t_unitaire_cdf(z, n2)                     # noqa: E731
        c5 = lambda z: t_unitaire_cdf(z, n5)                     # noqa: E731
        N = stats.norm.cdf
        return {"B0": prob(forme, x, 0.0, e["B0"], N), "V1": prob(forme, x, 0.0, e["V1"], N),
                "V2": prob(forme, x, 0.0, e["B0"], c2), "V3": prob(forme, x, 0.0, e["V3"], N),
                "V4": prob(forme, x, e["m4"], e["B0"], N), "V5": prob(forme, x, 0.0, e["V5"], c5)}

    def questions(self, epreuve: bool = True):
        for i in self.departs():
            if (self.jours[i] >= COUPURE) != epreuve:
                continue
            for h in HORIZONS:
                o = issues(self.jours, self.s, i, h)
                if not o:
                    continue
                e = self.etat(i, h)
                s0 = float(self.s[i])
                for sgn in (1, -1):
                    for ec in ECARTS:
                        k = s0 * (1 + sgn * ec)
                        x = math.log(k / s0)
                        for forme in ("date", "touche"):
                            if forme == "date":
                                y = int(o["s_fin"] > k) if sgn > 0 else int(o["s_fin"] < k)
                            else:
                                y = int(o["max"] >= k) if sgn > 0 else int(o["min"] <= k)
                            yield {"actif": self.nom, "depart": self.jours[i], "mois": self.jours[i][:7], "h": h,
                                   "ecart": sgn * ec, "forme": forme, "y": y, "p": self.probas(i, h, x, forme, e)}


# ---------------------------------------------------------------- mesure
def bootstrap(qs: list[dict], bras: str) -> dict:
    par_mois = defaultdict(lambda: [0.0, 0])
    for q in qs:
        d = perte(q["p"][bras], q["y"]) - perte(q["p"]["B0"], q["y"])
        par_mois[q["mois"]][0] += d
        par_mois[q["mois"]][1] += 1
    mois = sorted(par_mois)
    S = np.array([par_mois[m][0] for m in mois])
    C = np.array([par_mois[m][1] for m in mois])
    moy = float(S.sum() / C.sum())
    rng = np.random.default_rng(GRAINE)
    tir = np.empty(TIRAGES)
    for t in range(TIRAGES):
        idx = rng.integers(0, len(mois), len(mois))
        tir[t] = S[idx].sum() / C[idx].sum()
    lo, hi = np.percentile(tir, [2.5, 97.5])
    p = 2 * min(float(np.mean(tir >= 0)), float(np.mean(tir <= 0)))
    return {"delta": round(moy, 5), "ic": [round(float(lo), 5), round(float(hi), 5)], "p": round(min(1.0, p), 4)}


def holm(ps: dict[str, float]) -> dict[str, float]:
    ordre = sorted(ps, key=ps.get)
    m, out, cumul = len(ordre), {}, 0.0
    for k, b in enumerate(ordre):
        cumul = max(cumul, min(1.0, (m - k) * ps[b]))
        out[b] = round(cumul, 4)
    return out


def moyennes(qs: list[dict]) -> dict:
    if not qs:
        return {}
    return {b: {"perte_log": round(sum(perte(q["p"][b], q["y"]) for q in qs) / len(qs), 5),
                "brier": round(sum((borne(q["p"][b]) - q["y"]) ** 2 for q in qs) / len(qs), 5)} for b in BRAS}


def calibration(qs: list[dict], bras: str) -> list[dict]:
    t = defaultdict(lambda: [0, 0.0, 0])
    for q in qs:
        p = borne(q["p"][bras])
        k = min(9, int(p * 10))
        t[k][0] += 1
        t[k][1] += p
        t[k][2] += q["y"]
    return [{"tranche": f"{k * 10}-{k * 10 + 10} %", "n": v[0], "p_moyenne": round(v[1] / v[0], 4),
             "part_oui": round(v[2] / v[0], 4)} for k, v in sorted(t.items())]


def vraies_questions(actifs: dict[str, Actif]) -> dict:
    """Vérification secondaire, descriptive : vraies questions de seuil déjà résolues (même lecture que le calibrage
    d'origine, mise_au_point/seuils_prix_essai.py)."""
    sys.path.insert(0, str(RACINE / "mise_au_point"))
    sys.path.insert(0, str(RACINE))
    import seuils_prix_essai as spe
    lignes = []
    for q in spe.questions():
        a = actifs.get(q["actif"])
        if not a:
            continue
        i = bisect.bisect_left(a.jours, q["jeu"]) - 1
        if i < CHAUFFE + 1:
            continue
        hd = max(1, (date.fromisoformat(q["fin"]) - date.fromisoformat(q["jeu"])).days)
        hr = min(HORIZONS, key=lambda h: abs(h - hd))
        e = a.etat(i, hd)
        s0 = float(a.s[i])
        x = math.log(q["k"] / s0)
        if x == 0:
            continue
        if q["type"] == "date" and (x > 0) != q["au_dessus"]:
            # « au-dessus » d'un seuil sous le cours (ou l'inverse) : probabilité complémentaire
            p = {b: 1 - v for b, v in a_probas(a, i, hd, hr, x, "date", e).items()}
        else:
            p = a_probas(a, i, hd, hr, x, "date" if q["type"] == "date" else "touche", e)
        lignes.append({"cle": q["cle"], "y": q["y"], "p": p})
    return {"n": len(lignes), "questions_distinctes": len({l["cle"] for l in lignes}), "pertes": moyennes(lignes)}


def a_probas(a: Actif, i: int, hd: int, hr: int, x: float, forme: str, e: dict) -> dict:
    sauve2, sauve5 = a.nu2, a.nu5
    a.nu2, a.nu5 = {**a.nu2, hd: a.nu2[hr]}, {**a.nu5, hd: a.nu5[hr]}
    try:
        return a.probas(i, hd, x, forme, e)
    finally:
        a.nu2, a.nu5 = sauve2, sauve5


def principal() -> dict:
    cours, fomc = lire_cours(), lire_fomc()
    actifs = {}
    for nom in ACTIFS:
        if nom in cours:
            a = Actif(nom, *cours[nom], fomc)
            a.regler_nu()
            actifs[nom] = a
    qs = [q for a in actifs.values() for q in a.questions(epreuve=True)]
    bs = {b: bootstrap(qs, b) for b in BRAS[1:]}
    ph = holm({b: v["p"] for b, v in bs.items()})
    noms = {"V1": "Les vagues d'agitation", "V2": "Les queues épaisses", "V3": "Les rendez-vous datés",
            "V4": "La direction", "V5": "L'ensemble"}
    bras = [{"id": b, "nom": noms[b], **bs[b], "p_holm": ph[b], "gagne": ph[b] < 0.05 and bs[b]["delta"] < 0}
            for b in BRAS[1:]]
    par = lambda cle: {k: {b: round(sum(perte(q["p"][b], q["y"]) - perte(q["p"]["B0"], q["y"]) for q in v) / len(v), 5)
                           for b in BRAS[1:]} for k, v in sorted(groupe(qs, cle).items())}
    r = {
        "preenregistrement": "preenregistrements/marches-largeur.md",
        "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "epreuve": {"questions": len(qs), "departs": len({(q["actif"], q["depart"]) for q in qs}),
                    "premier_depart": min(q["depart"] for q in qs), "dernier_depart": max(q["depart"] for q in qs),
                    "mois": len({q["mois"] for q in qs})},
        "pertes": moyennes(qs),
        "bras": bras,
        "lecture_difference_moins_B0": {"par_actif": par("actif"), "par_horizon": par("h"), "par_forme": par("forme")},
        "calibration": {b: calibration(qs, b) for b in ("B0", "V5")},
        "parametres": {n: {"garch": [round(v, 8) for v in a.th], "excès_fomc": a.e_fomc,
                           "nu_V2": a.nu2, "nu_V5": a.nu5} for n, a in actifs.items()},
        "verification_secondaire_vraies_questions": vraies_questions(actifs),
        "note": "perte logarithmique, plus bas = mieux ; delta = bras − B0 (négatif : le bras fait mieux) ; "
                "intervalle à 95 % par rééchantillonnage par mois de départ ; Holm sur les cinq bras.",
    }
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def groupe(qs, cle):
    g = defaultdict(list)
    for q in qs:
        g[NOMS.get(q[cle], q[cle]) if cle == "actif" else q[cle]].append(q)
    return g


if __name__ == "__main__":
    if SORTIE.exists() and "--refaire" not in sys.argv:
        print("registre/marches-largeur.json existe déjà : une seule passe (préenregistrement).")
        sys.exit(1)
    res = principal()
    print(json.dumps({"epreuve": res["epreuve"], "bras": res["bras"]}, ensure_ascii=False, indent=1))
