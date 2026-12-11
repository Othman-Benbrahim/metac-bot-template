"""Modèle d'évaluation qui apprend : champion et challengers sur les questions de seuil de prix (demande de l'auteur,
2026-12-11, 13 h 54 ; plan compris à 14 h 01 ; plan : projet claude/plan-apprentissage-champion-challengers-2026-12-11).

Chaque passage (tâche serveur quotidienne, après la collecte FRED) :
  1. RÉGLAGES DU MOIS : le premier passage d'un mois recalcule, sur tout l'historique strictement antérieur au 1er du
     mois, les réglages appris (degrés de liberté de la loi de Student par actif et horizon ; poids w du mélange de
     volatilités « naissance ») ; versions datées dans registre/apprentissage/reglages.json, jamais réécrites.
  2. PRÉVISIONS À L'AVANCE : pour chaque actif et pour la date du jour, les 48 questions du banc (horizons 7, 30, 90
     jours ; seuils ±2, 5, 10, 20 % ; « à la date » et « atteint avant », jugées sur les clôtures) ; probabilité de chaque
     méthode, scellée dans registre/apprentissage/previsions.jsonl ; une prévision écrite n'est jamais modifiée.
     Au premier passage, reconstitution du passé (« rétro ») de 2023 à hier, un départ tous les 5 jours de cotation,
     avec les réglages de chaque mois calculés sur le seul passé : registre/apprentissage/previsions-retro.jsonl.gz,
     écrit une fois.
  3. NOTATION : questions échues confrontées aux clôtures réelles ; perte logarithmique bornée [0,001 ; 0,999] ;
     registre/apprentissage/scores.json (courbes cumulées par actif et méthode, phase rétro et phase en avant).

Méthodes :
  - en_service : la brique telle qu'en service (volatilité des 30 clôtures, Student NU_V2 jusqu'à 120 jours,
    correction de continuité pour « atteint avant », dérive NASDAQ du ciblage de volatilité) ;
  - appris : la même, degrés de liberté réappris chaque mois sur tout le passé disponible ;
  - naissance : la même, volatilité mêlée mois / année après un choc (essai marches-naissance, critère atteint, non
    mis en service), poids w réappris chaque mois ;
  - agitation : la même, volatilité des 5 premiers jours multipliée par l'agitation annoncée (paramètres FIGÉS de la
    partie 2 préenregistrée de marches-agitation ; NASDAQ, bitcoin, éther).
Le bot ne change jamais tout seul : remplacer la brique en service exige un essai, la relecture et la décision.
"""
from __future__ import annotations

import gzip
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import seuils_prix as spx

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE))
from mise_au_point import marches_largeur as ml  # noqa: E402

REG = Path(os.environ.get("ALPHABET_REGISTRE", RACINE / "registre"))
DOSSIER = REG / "apprentissage"
ACTIFS = {"SP500": 252, "NASDAQCOM": 252, "DJIA": 252, "CBBTCUSD": 365, "CBETHUSD": 365, "DCOILBRENTEU": 252,
          "DCOILWTICO": 252}
HORIZONS, ECARTS = (7, 30, 90), (0.02, 0.05, 0.10, 0.20)
METHODES = ("en_service", "appris", "naissance", "agitation")
DEBUT_RETRO, PAS_RETRO = "2023-01-01", 5
SEUIL_CHOC, GRILLE_W = 1.25, [round(0.05 * k, 2) for k in range(21)]
FINANCEMENT = {"CBBTCUSD": "BTCUSDT", "CBETHUSD": "ETHUSDT"}


# ------------------------------------------------------------------ données
class Cours:
    def __init__(self):
        self.p = {a: [(j, v) for j, v in spx.points(a) if v > 0] for a in ACTIFS}
        self.j = {a: [j for j, _ in v] for a, v in self.p.items()}
        self.v = {a: np.array([x for _, x in v]) for a, v in self.p.items()}

    def avant(self, a: str, jour: str) -> int:
        """Indice du dernier cours strictement avant `jour` (−1 si aucun)."""
        import bisect
        return bisect.bisect_left(self.j[a], jour) - 1

    def sigma(self, a: str, i: int, n: int) -> float | None:
        if i < n:
            return None
        r = np.diff(np.log(self.v[a][i - n:i + 1]))
        return float(np.std(r, ddof=1)) * math.sqrt(ACTIFS[a])

    def issue(self, a: str, jour: str, fin: str) -> dict | None:
        """Clôtures de `jour` à `fin` inclus ; None si `fin` dépasse le dernier cours connu."""
        import bisect
        J, V = self.j[a], self.v[a]
        if not J or fin > J[-1]:
            return None
        d, f = self.avant(a, jour) + 1, bisect.bisect_right(J, fin)
        if f <= d:
            return None
        x = V[d:f]
        return {"s_fin": float(x[-1]), "max": float(x.max()), "min": float(x.min())}


# ------------------------------------------------------------------ réglages appris
def regler(C: Cours, coupure: str) -> dict:
    """Réglages appris sur tout l'historique strictement avant `coupure` (questions échues avant elle)."""
    out = {"coupure": coupure, "nu": {}, "w": None}
    choc_q = []
    for a, N in ACTIFS.items():
        J, V = C.j[a], C.v[a]
        out["nu"][a] = {}
        for h in HORIZONS:
            z = []
            for i in range(N + 1, len(J), PAS_RETRO):
                fin = (date.fromisoformat(J[i]) + timedelta(days=h)).isoformat()
                if fin >= coupure:
                    break
                s30 = C.sigma(a, i, 30)
                o = C.issue(a, J[i] + "~", fin)          # clôtures strictement après le départ
                if not s30 or not o:
                    continue
                z.append(math.log(o["s_fin"] / V[i]) / (s30 * math.sqrt(h / 365)))
                s1 = C.sigma(a, i, N)
                if s1 and s30 / s1 > SEUIL_CHOC:
                    choc_q.append((a, i, h, s30, s1, o))
            out["nu"][a][str(h)] = ml.nu_ajuster(np.array(z)) if len(z) >= 30 else None
    if choc_q:
        def perte_w(w):
            t = 0.0
            for a, i, h, s30, s1, o in choc_q:
                s0 = float(C.v[a][i])
                sg = s30 ** w * s1 ** (1 - w)
                nu = spx.NU_V2.get(a, {}).get(h)
                for sgn in (1, -1):
                    for ec in ECARTS:
                        k = s0 * (1 + sgn * ec)
                        for forme in ("date", "touche"):
                            p = proba(forme, s0, k, sgn > 0, sg, h, nu, ACTIFS[a])
                            t += ml.perte(p, issue_y(forme, sgn, k, o))
            return t
        out["w"] = min(GRILLE_W, key=perte_w)
    out["questions_choc"] = len(choc_q)
    return out


def issue_y(forme: str, sgn: int, k: float, o: dict) -> int:
    if forme == "date":
        return int(o["s_fin"] > k) if sgn > 0 else int(o["s_fin"] < k)
    return int(o["max"] >= k) if sgn > 0 else int(o["min"] <= k)


def proba(forme: str, s0: float, k: float, au_dessus: bool, sigma: float, h: int, nu, par_an: int,
          m: float = 0.0, sigma5: float | None = None) -> float:
    """Probabilité comme la brique : dérive m (seuil déplacé), Student nu, continuité pour « atteint avant » ;
    sigma5 : volatilité des 5 premiers jours si différente (agitation)."""
    t = h / 365
    if sigma5 is not None:
        n = par_an * t
        kk = min(5.0, n)
        sigma = math.sqrt((kk * sigma5 ** 2 + (n - kk) * sigma ** 2) / n)
    ke = k * math.exp(-m)
    if forme == "touche" and (ke - s0) * (k - s0) < 0:
        ke = s0
    if forme == "date":
        return spx.p_a_la_date(s0, ke, sigma, t, au_dessus, nu)
    return spx.p_atteint_avant(s0, ke, sigma, t, nu, par_an)


# ------------------------------------------------------------------ agitation (paramètres figés)
def agitation_parametres() -> dict:
    f = REG / "marches-agitation.json"
    return json.loads(f.read_text(encoding="utf-8")).get("parametres_figes", {}) if f.exists() else {}


def financement(prod: str) -> dict[str, float]:
    import csv
    f = REG / "bots-financement.csv"
    if not f.exists():
        return {}
    return {r["jour"]: float(r["financement"]) for r in csv.DictReader(open(f, encoding="utf-8")) if r["produit"] == prod}


def multiplicateur(C: Cours, a: str, i: int, jour: str, P: dict, FIN: dict) -> float | None:
    if a not in P:
        return None
    if a in FINANCEMENT:
        f = FIN.get(a, {})
        av = [j for j in f if j < jour]
        if not av:
            return None
        x = f[max(av)]
    else:
        e1, e0 = (C.sigma(a, i, 20), C.sigma(a, i - 1, 20))
        if not e1 or not e0:
            return None
        flux = min(2.0, 0.10 / e1) / min(2.0, 0.10 / e0) - 1
        x = max(0.0, -flux)
    return math.exp(P[a]["c"] * (x - P[a]["moyenne_signal"]))


# ------------------------------------------------------------------ prévisions d'un jour
def prevoir(C: Cours, a: str, jour: str, R: dict, AG: dict, FIN: dict, retro: bool) -> dict | None:
    i = C.avant(a, jour)
    N = ACTIFS[a]
    if i < N + 1 or (date.fromisoformat(jour) - date.fromisoformat(C.j[a][i])).days > spx.FRAICHEUR_JOURS:
        return None
    s0 = float(C.v[a][i])
    s30, s1 = C.sigma(a, i, 30), C.sigma(a, i, N)
    if not s30:
        return None
    m = spx.derive_ciblage(a, jour)
    w = R.get("w")
    s_nais = (s30 ** w * s1 ** (1 - w)) if (w is not None and s1 and s30 / s1 > SEUIL_CHOC) else s30
    mult = multiplicateur(C, a, i, jour, AG, FIN)
    Q = []
    for h in HORIZONS:
        nu_s = spx.NU_V2.get(a, {}).get(h)
        nu_a = (R.get("nu", {}).get(a) or {}).get(str(h)) or nu_s
        mm = m if h <= 90 else 0.0
        for sgn in (1, -1):
            for ec in ECARTS:
                k = s0 * (1 + sgn * ec)
                for forme in ("date", "touche"):
                    p = {"en_service": proba(forme, s0, k, sgn > 0, s30, h, nu_s, N, mm),
                         "appris": proba(forme, s0, k, sgn > 0, s30, h, nu_a, N, mm),
                         "naissance": proba(forme, s0, k, sgn > 0, s_nais, h, nu_s, N, mm)}
                    if mult is not None:
                        p["agitation"] = proba(forme, s0, k, sgn > 0, s30, h, nu_s, N, mm, s30 * mult)
                    Q.append({"h": h, "sgn": sgn, "ec": ec, "forme": forme, "k": round(k, 6),
                              "p": {x: round(min(0.99, max(0.01, v)), 4) for x, v in p.items()}})
    return {"jour": jour, "actif": a, "s0": s0, "date_cours": C.j[a][i], "retro": retro,
            "reglages": R.get("coupure"), "questions": Q}


# ------------------------------------------------------------------ notation
def noter(C: Cours, lignes: list[dict]) -> dict:
    S = {}
    for phase in ("retro", "avant"):
        for a in ACTIFS:
            cum = {m: 0.0 for m in METHODES}
            nb = {m: 0 for m in METHODES}
            courbe = []
            for L in sorted((l for l in lignes if l["actif"] == a and l["retro"] == (phase == "retro")), key=lambda l: l["jour"]):
                for q in L["questions"]:
                    fin = (date.fromisoformat(L["jour"]) + timedelta(days=q["h"])).isoformat()
                    o = C.issue(a, L["jour"], fin)
                    if not o:
                        continue
                    y = issue_y(q["forme"], q["sgn"], q["k"], o)
                    for m, p in q["p"].items():
                        cum[m] += ml.perte(p, y)
                        nb[m] += 1
                if nb["en_service"]:
                    courbe.append({"jour": L["jour"], "n": nb["en_service"],
                                   **{m: round((cum[m] / nb[m]) - (cum["en_service"] / nb["en_service"]), 6)
                                      for m in METHODES if nb[m] and m != "en_service"},
                                   "perte_en_service": round(cum["en_service"] / nb["en_service"], 5)})
            S.setdefault(phase, {})[a] = {"questions_notees": nb, "courbe": courbe[-400:]}
    return S


# ------------------------------------------------------------------ passage
def lire_jsonl(f: Path) -> list[dict]:
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def reglages_du_mois(C: Cours, jour: str, R_hist: dict) -> dict:
    mois = jour[:7] + "-01"
    if mois not in R_hist:
        R_hist[mois] = regler(C, mois)
    return R_hist[mois]


def passer(aujourdhui: str | None = None) -> dict:
    aujourdhui = aujourdhui or datetime.now(timezone.utc).date().isoformat()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    fR, fP, fS = DOSSIER / "reglages.json", DOSSIER / "previsions.jsonl", DOSSIER / "scores.json"
    fRetro = DOSSIER / "previsions-retro.jsonl.gz"
    R_hist = json.loads(fR.read_text(encoding="utf-8")) if fR.exists() else {}
    retro = [json.loads(l) for l in gzip.open(fRetro, "rt", encoding="utf-8")] if fRetro.exists() else []
    lignes = lire_jsonl(fP)
    deja = {(l["actif"], l["jour"]) for l in lignes}
    C = Cours()
    AG = agitation_parametres()
    FIN = {a: financement(p) for a, p in FINANCEMENT.items()}
    nouvelles = []
    if not retro:                                     # reconstitution du passé, une seule fois
        for a in ACTIFS:
            for i in range(0, len(C.j[a]), PAS_RETRO):
                j = C.j[a][i]
                if j < DEBUT_RETRO or j >= aujourdhui:
                    continue
                jour = (date.fromisoformat(j) + timedelta(days=1)).isoformat()   # prévision faite le lendemain du cours
                if jour >= aujourdhui:
                    continue
                L = prevoir(C, a, jour, reglages_du_mois(C, jour, R_hist), AG, FIN, True)
                if L:
                    retro.append(L)
        with gzip.open(fRetro, "wt", encoding="utf-8") as f:
            for L in retro:
                f.write(json.dumps(L, ensure_ascii=False, separators=(",", ":")) + "\n")
    for a in ACTIFS:
        if (a, aujourdhui) not in deja:
            L = prevoir(C, a, aujourdhui, reglages_du_mois(C, aujourdhui, R_hist), AG, FIN, False)
            if L:
                nouvelles.append(L)
    with open(fP, "a", encoding="utf-8") as f:
        for L in nouvelles:
            f.write(json.dumps(L, ensure_ascii=False, separators=(",", ":")) + "\n")
    fR.write_text(json.dumps(dict(sorted(R_hist.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    S = {"genere": aujourdhui, "methodes": list(METHODES), "phases": noter(C, retro + lignes + nouvelles)}
    fS.write_text(json.dumps(S, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return {"nouvelles_en_avant": len(nouvelles), "en_avant": len(lignes) + len(nouvelles), "retro": len(retro),
            "reglages": len(R_hist)}


if __name__ == "__main__":
    print(json.dumps(passer(sys.argv[1] if len(sys.argv) > 1 else None), ensure_ascii=False))
