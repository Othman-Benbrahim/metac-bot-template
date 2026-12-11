"""Trois essais préenregistrés du 2026-12-11 (validés à 2 h 46) : marches-naissance, marches-chiffres-ronds,
marches-stablecoins (preenregistrements/*.md). Une seule passe par essai.

    uv run python mise_au_point/marches_pistes.py naissance
    uv run python mise_au_point/marches_pistes.py ronds
    uv run python mise_au_point/marches_pistes.py stablecoins
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marches_largeur as ml  # noqa: E402
import marches_matriochka as mm  # noqa: E402
import marches_seance as ms  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
REG = RACINE / "registre"
SEUIL_CHOC = 1.25
GRILLE_W = [round(0.05 * k, 2) for k in range(21)]
PAS_RONDS = {"BTC-USD": 5000.0, "ETH-USD": 500.0, "LTC-USD": 10.0, "BCH-USD": 50.0}
DECALAGE_TEMOIN = 0.37


def maintenant() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def mesure(qs: list[dict], bras: list[str]) -> dict:
    for q in qs:
        q["p"]["B0"] = q["p"]["R"]
    bs = {b: ml.bootstrap(qs, b) for b in bras}
    ph = ml.holm({b: v["p"] for b, v in bs.items()})
    return {"questions": len(qs), "mois": len({q["mois"] for q in qs}),
            "pertes": {b: round(sum(ml.perte(q["p"][b], q["y"]) for q in qs) / len(qs), 5) for b in ["R"] + bras},
            "part_oui": round(sum(q["y"] for q in qs) / len(qs), 4),
            "p_moyennes": {b: round(sum(ml.borne(q["p"][b]) for q in qs) / len(qs), 4) for b in ["R"] + bras},
            "bras": [{"id": b, **bs[b], "p_holm": ph[b], "gagne": ph[b] < 0.05 and bs[b]["delta"] < 0} for b in bras]}


def ecrire(nom: str, r: dict) -> None:
    f = REG / f"{nom}.json"
    if f.exists():
        raise SystemExit(f"registre/{nom}.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


# ======================================================================== 1. naissance des questions
def sig(r: np.ndarray, i: int, n: int, N: int) -> float:
    """Volatilité annuelle des n rendements jusqu'au rendement d'indice i-1 inclus (cours du jour i connu)."""
    x = r[max(0, i - n):i]
    return float(np.std(x, ddof=1)) * math.sqrt(N) if len(x) >= 20 else float("nan")


def questions_naissance(serie: str, jours: list[str], s: np.ndarray, dmin: str, dmax: str, fmax: str) -> list[dict]:
    N = mm.PAR_AN[serie]
    r = np.diff(np.log(s))
    out = []
    for i in range(N + 1, len(jours), ml.PAS_DEPART):
        d = jours[i]
        if d < dmin or d > dmax:
            continue
        s30, s1 = sig(r, i, 30, N), sig(r, i, N, N)
        if not (s30 > 0 and s1 > 0):
            continue
        choc = s30 / s1 > SEUIL_CHOC
        for h in ml.HORIZONS:
            o = ml.issues(jours, s, i, h)
            if not o or o["fin"] > fmax:
                continue
            nu = mm.NU_V2.get(serie, {}).get(h) if h <= 120 else None
            s0 = float(s[i])
            for sgn in (1, -1):
                for ec in ml.ECARTS:
                    k = s0 * (1 + sgn * ec)
                    x = math.log(k / s0)
                    for forme in ("date", "touche"):
                        y = (int(o["s_fin"] > k) if sgn > 0 else int(o["s_fin"] < k)) if forme == "date" else \
                            (int(o["max"] >= k) if sgn > 0 else int(o["min"] <= k))
                        out.append({"actif": serie, "depart": d, "mois": d[:7], "h": h, "forme": forme, "y": y,
                                    "choc": choc, "x": x, "s30": s30, "s1": s1, "nu": nu, "N": N})
    return out


def p_naissance(q: dict, w: float) -> float:
    sg = q["s30"] ** w * q["s1"] ** (1 - w)
    s = sg * math.sqrt(q["h"] / 365)
    return mm.proba_base(q["forme"], q["x"], s, sg / math.sqrt(q["N"]), q["nu"], q["forme"] == "touche")


def naissance() -> dict:
    series = mm.lire()
    anciens = {k: v for k, v in series.items() if k in mm.ANCIENS}
    # partie A, descriptive : rapport σ30/σ365 au jour où les vraies questions sont posées, contre tous les jours
    sys.path.insert(0, str(RACINE))
    import seuils_prix_essai as spe
    vus, nais = set(), []
    for q in spe.questions():
        if q["actif"] not in anciens or (q["actif"], q["jeu"]) in vus:
            continue
        vus.add((q["actif"], q["jeu"]))
        jours, s = anciens[q["actif"]]
        i = bisect.bisect_left(jours, q["jeu"]) - 1
        N = mm.PAR_AN[q["actif"]]
        r = np.diff(np.log(s))
        if i > N:
            a, b = sig(r, i, 30, N), sig(r, i, N, N)
            if a > 0 and b > 0:
                nais.append(math.log(a / b))
    tous = []
    for serie, (jours, s) in anciens.items():
        N = mm.PAR_AN[serie]
        r = np.diff(np.log(s))
        for i in range(N + 1, len(jours), 5):
            if jours[i] >= "2024-01-01":
                a, b = sig(r, i, 30, N), sig(r, i, N, N)
                if a > 0 and b > 0:
                    tous.append(math.log(a / b))
    partA = {"naissances": len(nais), "log_rapport_moyen_naissances": round(float(np.mean(nais)), 4) if nais else None,
             "part_apres_choc_naissances": round(float(np.mean(np.exp(nais) > SEUIL_CHOC)), 4) if nais else None,
             "jours_temoins_2024_2026": len(tous), "log_rapport_moyen_temoins": round(float(np.mean(tous)), 4),
             "part_apres_choc_temoins": round(float(np.mean(np.exp(tous) > SEUIL_CHOC)), 4)}
    # partie B : réglage de w sur les départs « après choc » de 2015-2020
    reg, ep = [], []
    for serie, (jours, s) in anciens.items():
        reg += [q for q in questions_naissance(serie, jours, s, "0000", "2020-12-31", "2020-12-31") if q["choc"]]
        ep += questions_naissance(serie, jours, s, "2021-01-01", "9999", "9999")
    w = min(GRILLE_W, key=lambda w: sum(ml.perte(p_naissance(q, w), q["y"]) for q in reg))
    for q in ep:
        q["p"] = {"R": p_naissance(q, 1.0), "N1": p_naissance(q, w)}
    choc = [q for q in ep if q["choc"]]
    r = {"preenregistrement": "preenregistrements/marches-naissance.md", "calcule": maintenant(),
         "partie_A": partA, "w_regle": w, "n_reglage_apres_choc": len(reg),
         "epreuve_apres_choc": mesure(choc, ["N1"]),
         "lecture_tous_departs": mesure([dict(q, p=dict(q["p"])) for q in ep], ["N1"])}
    ecrire("marches-naissance", r)
    return r


# ======================================================================== 2. chiffres ronds
def p_seance(produit: str, d: dict, i: int, x: float, h: int) -> float:
    """La brique en service pour une question « atteint avant » jugée en séance : Parkinson (repli clôtures si > 3×),
    Student du bitcoin et de l'éther jusqu'à 120 jours."""
    s_cl, s_pk = ms.vols(d, i)
    sg = s_pk if s_pk <= 3 * s_cl else s_cl
    return ms.p_touche(x, sg, h, ms.nu_de(produit, h))


def niveaux_ronds(s0: float, pas: float) -> list[tuple[float, int]]:
    out = []
    k = math.floor(s0 * 0.8 / pas) * pas
    while k <= s0 * 1.2 + pas:
        if k > 0 and 0.02 <= abs(k / s0 - 1) <= 0.20:
            out.append((k, 1 if k > s0 else -1))
        k += pas
    return out


def questions_ronds(produit: str, d: dict, dmin: str, dmax: str) -> list[dict]:
    jours, pas = d["jours"], PAS_RONDS[produit]
    out = []
    for i in range(ml.CHAUFFE + 1, len(jours), ml.PAS_DEPART):
        dep = jours[i]
        if dep < dmin or dep > dmax:
            continue
        s0 = float(d["cloture"][i])
        for h in ml.HORIZONS:
            fin = ml.plus(dep, h)
            if fin > jours[-1]:
                continue
            j = bisect.bisect_right(jours, fin) - 1
            if j <= i:
                continue
            hmax, bmin = float(d["haut"][i + 1:j + 1].max()), float(d["bas"][i + 1:j + 1].min())
            for k, sgn in niveaux_ronds(s0, pas):
                for rond, kk in ((True, k), (False, k + sgn * DECALAGE_TEMOIN * pas)):
                    if not 0.02 <= abs(kk / s0 - 1) <= 0.20:
                        continue
                    y = int(hmax >= kk) if sgn > 0 else int(bmin <= kk)
                    out.append({"actif": produit, "depart": dep, "mois": dep[:7], "h": h, "rond": rond, "y": y,
                                "r": p_seance(produit, d, i, math.log(kk / s0), h)})
    return out


def ajuster_gamma(qs: list[dict]) -> float:
    grille = np.arange(-1.5, 1.51, 0.05)
    L = np.array([mm.logit(q["r"]) for q in qs])
    Y = np.array([q["y"] for q in qs])
    best = min(grille, key=lambda g: float(np.sum(np.logaddexp(0, L + g) - Y * (L + g))))
    return float(round(best, 2))


def ronds() -> dict:
    series = ms.lire()
    reg, ep = [], []
    for p, d in series.items():
        reg += questions_ronds(p, d, "0000", "2020-12-31")
        ep += questions_ronds(p, d, "2023-01-01", "9999")
    reg = [q for q in reg if ml.plus(q["depart"], q["h"]) <= "2020-12-31"]
    g = ajuster_gamma([q for q in reg if q["rond"]])
    for q in ep:
        z = mm.logit(q["r"]) + (g if q["rond"] else 0.0)
        q["p"] = {"R": q["r"], "O1": 1 / (1 + math.exp(-z))}

    def ecart(qs):
        return {"n": len(qs), "realise": round(sum(q["y"] for q in qs) / len(qs), 4),
                "annonce": round(sum(q["r"] for q in qs) / len(qs), 4)} if qs else {"n": 0}
    r = {"preenregistrement": "preenregistrements/marches-chiffres-ronds.md", "calcule": maintenant(), "gamma_regle": g,
         "n_reglage_ronds": sum(q["rond"] for q in reg),
         "lecture_reglage": {"ronds": ecart([q for q in reg if q["rond"]]), "temoins": ecart([q for q in reg if not q["rond"]])},
         "epreuve_seuils_ronds": mesure([q for q in ep if q["rond"]], ["O1"]),
         "lecture_epreuve": {"ronds": ecart([q for q in ep if q["rond"]]), "temoins": ecart([q for q in ep if not q["rond"]])}}
    ecrire("marches-chiffres-ronds", r)
    return r


# ======================================================================== 3. stablecoins
def lire_stablecoins(f: Path = REG / "stablecoins.csv") -> tuple[list[str], np.ndarray]:
    L = sorted((r["jour"], float(r["offre_usd"])) for r in csv.DictReader(f.open(encoding="utf-8")) if float(r["offre_usd"]) > 0)
    return [j for j, _ in L], np.array([v for _, v in L])


def z_offre(jours: list[str], v: np.ndarray, avant: str) -> float | None:
    """z de la variation sur 7 jours de l'offre (log), comparée aux 90 jours précédents, connue la veille de `avant`."""
    i = bisect.bisect_left(jours, avant) - 1
    if i < 100:
        return None
    lv = np.log(v)
    d7 = lv[7:i + 1] - lv[:i + 1 - 7]
    if len(d7) < 91:
        return None
    hist = d7[-91:-1]
    sd = float(np.std(hist, ddof=1))
    return float((d7[-1] - hist.mean()) / sd) if sd > 0 else None


def questions_stablecoins(produit: str, d: dict, sj: list[str], sv: np.ndarray, dmin: str, dmax: str, fmax: str) -> list[dict]:
    jours = d["jours"]
    out = []
    for i in range(ml.CHAUFFE + 1, len(jours), ml.PAS_DEPART):
        dep = jours[i]
        if dep < dmin or dep > dmax:
            continue
        z = z_offre(sj, sv, dep)
        if z is None:
            continue
        s_cl, s_pk = ms.vols(d, i)
        s0 = float(d["cloture"][i])
        for h in ml.HORIZONS:
            fin = ml.plus(dep, h)
            if fin > fmax or fin > jours[-1]:
                continue
            j = bisect.bisect_right(jours, fin) - 1
            if j <= i:
                continue
            hmax, bmin, sfin = float(d["haut"][i + 1:j + 1].max()), float(d["bas"][i + 1:j + 1].min()), float(d["cloture"][j])
            nu = ms.nu_de(produit, h)
            for sgn in (1, -1):
                for ec in ml.ECARTS:
                    k = s0 * (1 + sgn * ec)
                    for forme in ("date", "touche"):
                        y = (int(sfin > k) if sgn > 0 else int(sfin < k)) if forme == "date" else \
                            (int(hmax >= k) if sgn > 0 else int(bmin <= k))
                        sg = (s_pk if s_pk <= 3 * s_cl else s_cl) if forme == "touche" else s_cl
                        out.append({"actif": produit, "depart": dep, "mois": dep[:7], "h": h, "forme": forme, "y": y,
                                    "x": math.log(k / s0), "sg": sg, "nu": nu, "z": z})
    return out


def p_stable(q: dict, beta: float = 0.0, delta: float = 0.0) -> float:
    s = q["sg"] * (1 + beta * abs(q["z"])) * math.sqrt(q["h"] / 365)
    cdf = stats.norm.cdf if q["nu"] is None else (lambda u: ml.t_unitaire_cdf(u, q["nu"]))
    return ml.prob(q["forme"], q["x"] - delta * q["z"] * s, 0.0, s, cdf)


def stablecoins() -> dict:
    sj, sv = lire_stablecoins()
    series = {k: v for k, v in ms.lire().items() if k in ("BTC-USD", "ETH-USD")}
    reg, ep = [], []
    for p, d in series.items():
        reg += questions_stablecoins(p, d, sj, sv, "2018-01-01", "2020-12-31", "2020-12-31")
        ep += questions_stablecoins(p, d, sj, sv, "2021-01-01", "9999", "9999")
    beta = min(np.arange(0, 0.51, 0.02), key=lambda b: sum(ml.perte(p_stable(q, b), q["y"]) for q in reg))
    delta = min(np.arange(-0.5, 0.51, 0.05), key=lambda dl: sum(ml.perte(p_stable(q, 0.0, dl), q["y"]) for q in reg))
    for q in ep:
        q["p"] = {"R": p_stable(q), "S1": p_stable(q, beta), "S2": p_stable(q, 0.0, delta)}
    r = {"preenregistrement": "preenregistrements/marches-stablecoins.md", "calcule": maintenant(),
         "offre": {"premier": sj[0], "dernier": sj[-1], "jours": len(sj)}, "beta_regle": round(float(beta), 2),
         "delta_regle": round(float(delta), 2), "n_reglage": len(reg), "epreuve": mesure(ep, ["S1", "S2"])}
    ecrire("marches-stablecoins", r)
    return r


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    f = {"naissance": naissance, "ronds": ronds, "stablecoins": stablecoins}.get(mode)
    if not f:
        raise SystemExit(__doc__)
    r = f()
    print(json.dumps(r, ensure_ascii=False, indent=1)[:6000])
