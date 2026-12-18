"""Fourchettes numériques : extension des fourchettes calibrées à d'autres séries de niveau (préenregistrement
preenregistrements/fourchettes-familles.md, validé le 2026-12-17 à 21 h 19). Passe unique ; rien n'est branché.

Familles : taux (FRED DGS2, DGS10, DGS30 ; normale sur la variation en points), changes (FRED DEXUSEU, DEXJPUS,
DEXCHUS, DEXMXUS, DEXBZUS ; log-normale sans dérive), métaux (Twelve Data XAU/USD, XAG/USD ; log-normale sans dérive).
Volatilité sur les 30 dernières variations ; centiles 10, 20, 40, 60, 80, 90 ; départs tous les 7 jours depuis 2018,
communs à toute une famille ; horizons 7 et 14 jours ; valeur réelle = première observation à l'échéance ou après.
Critère par famille : couverture 80 % dans [0,75 ; 0,85] et 60 % dans [0,55 ; 0,65], aux deux horizons.
Contrôles : 1. prix strictement antérieurs au départ ; 2. mêmes départs pour toutes les séries d'une famille ;
3. sanité : la brique en service (famille FRED du 20/11), recalculée par ce programme sur le fichier fred.csv du
commit de référence, retrouve sa couverture publiée (0,751 et 0,580 à 7 jours, 0,763 et 0,579 à 14 jours, 2 772 départs).

    TWELVEDATA_API_KEY=… python mise_au_point/fourchettes_familles.py     # écrit registre/fourchettes-familles.json
"""
from __future__ import annotations

import csv
import io
import json
import math
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))
SORTIE = ICI / "registre" / "fourchettes-familles.json"
FAMILLES = {
    "taux": {"series": ["DGS2", "DGS10", "DGS30"], "loi": "normale", "source": "fred"},
    "changes": {"series": ["DEXUSEU", "DEXJPUS", "DEXCHUS", "DEXMXUS", "DEXBZUS"], "loi": "lognormale", "source": "fred"},
    "metaux": {"series": ["XAU/USD", "XAG/USD"], "loi": "lognormale", "source": "twelvedata"},
}
# avenant du 2026-12-18 : passe des métaux seule (python … --metaux), argent chez Alpha Vantage, jours ouvrés seulement
METAUX_AVENANT = {"series": {"XAU/USD": "twelvedata", "XAG": "alphavantage"}, "loi": "lognormale"}
SORTIE_METAUX = ICI / "registre" / "fourchettes-familles-metaux.json"
PS = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)
FENETRE, JOURS_AN = 30, 252
DEBUT = "2018-01-01"
REFERENCE_COMMIT = "08254c8a"
REFERENCE = {7: (2772, 0.751, 0.580), 14: (2772, 0.763, 0.579)}
SERIES_REFERENCE = {"CBBTCUSD": 365, "CBETHUSD": 365, "DCOILBRENTEU": 252, "NASDAQCOM": 252, "SP500": 252, "DJIA": 252}


def quantile_normal(p: float) -> float:
    import seuils_prix as sp
    return sp.quantile_normal(p)


def fred(serie: str) -> list[tuple[str, float]]:
    import httpx
    import politesse
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60, follow_redirects=True) as c:
        if not politesse.autorise(c, "https://fred.stlouisfed.org/graph/fredgraph.csv"):
            print("::warning::FRED : refusé par robots.txt")
            return []
        for essai in range(3):
            try:
                r = c.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": serie, "cosd": "2016-06-01"})
                if r.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(10 * (essai + 1))
        else:
            return []
    out = []
    for row in csv.reader(io.StringIO(r.text)):
        if len(row) == 2 and row[0][:2] in ("19", "20"):
            try:
                out.append((row[0], float(row[1])))
            except ValueError:
                continue
    return out


def alphavantage(symbole: str, motif: list | None = None) -> list[tuple[str, float]]:
    """Avenant du 2026-12-18 (avant tout calcul sur les métaux) : l'argent n'est pas dans l'offre gratuite de Twelve
    Data ; historique quotidien d'Alpha Vantage (GOLD_SILVER_HISTORY, dollars par once), clé gratuite en secret.
    robots.txt vérifié (politesse.autorise ; absent chez alphavantage.co). `motif` reçoit la raison d'un échec, sans
    l'adresse ni la clé."""
    import os

    import httpx
    import politesse
    motif = motif if motif is not None else []
    cle = os.environ.get("ALPHAVANTAGE_API_KEY", "")
    if not cle:
        motif.append("clé Alpha Vantage absente")
        return []
    url = "https://www.alphavantage.co/query"
    try:
        with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60) as c:
            if not politesse.autorise(c, url):
                motif.append("refus du robots.txt")
                return []
            r = c.get(url, params={"function": "GOLD_SILVER_HISTORY", "symbol": symbole, "interval": "daily",
                                   "apikey": cle})
        d = r.json()
        if not isinstance(d, dict) or not isinstance(d.get("data"), list):
            motif.append(f"réponse sans données (http {r.status_code}, clés {list(d)[:4] if isinstance(d, dict) else type(d).__name__})")
            return []
        out = []
        for x in d["data"]:
            try:
                out.append((str(x["date"])[:10], float(x["price"])))
            except (KeyError, TypeError, ValueError):
                continue
        return sorted(out)
    except Exception as e:
        motif.append(f"échec de la requête ({type(e).__name__})")
        return []


def jours_ouvres(pts: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Avenant du 2026-12-18 : métaux, samedis et dimanches retirés (Alpha Vantage donne 7 jours sur 7 ; 252 jours/an)."""
    return [(j, v) for j, v in pts if date.fromisoformat(j).weekday() < 5]


def etat(pts: list[tuple[str, float]], avant: str, loi: str, jours_an: int = JOURS_AN) -> tuple[float, float, str] | None:
    """(dernière valeur strictement avant `avant`, volatilité annualisée, date de cette valeur)."""
    p = [(j, v) for j, v in pts if j < avant and (v > 0 or loi == "normale")]
    if len(p) < FENETRE + 1:
        return None
    vals = [v for _, v in p[-FENETRE - 1:]]
    r = ([math.log(b / a) for a, b in zip(vals[:-1], vals[1:])] if loi == "lognormale"
         else [b - a for a, b in zip(vals[:-1], vals[1:])])
    m = sum(r) / len(r)
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1))
    return p[-1][1], sd * math.sqrt(jours_an), p[-1][0]


def centiles(s0: float, sig: float, t: float, loi: str) -> dict[float, float]:
    if loi == "lognormale":
        return {p: s0 * math.exp(sig * math.sqrt(t) * quantile_normal(p)) for p in PS}
    return {p: s0 + sig * math.sqrt(t) * quantile_normal(p) for p in PS}


def mesurer(series: dict[str, list[tuple[str, float]]], loi: str, departs: list[date], jours_an: dict | None = None) -> dict:
    """Couvertures par série et ensemble ; départs communs (contrôle 2) ; contrôle 1 vérifié pour chaque fourchette."""
    res, tout, viol1 = {}, {7: [0, 0, 0], 14: [0, 0, 0]}, 0
    for nom, pts in series.items():
        par = {7: [0, 0, 0], 14: [0, 0, 0]}
        jours = [j for j, _ in pts]
        for d in departs:
            e = etat(pts, d.isoformat(), loi, (jours_an or {}).get(nom, JOURS_AN))
            if not e:
                continue
            s0, sig, j0 = e
            if j0 >= d.isoformat():
                viol1 += 1
                continue
            for h in (7, 14):
                cible = (d + timedelta(days=h)).isoformat()
                reel = next((v for j, v in pts if j >= cible), None)
                if reel is None:
                    continue
                q = centiles(s0, sig, h / 365, loi)
                par[h][0] += 1
                par[h][1] += q[0.1] <= reel <= q[0.9]
                par[h][2] += q[0.2] <= reel <= q[0.8]
        res[nom] = {f"{h} j": {"n": v[0], "couverture_80": round(v[1] / v[0], 3) if v[0] else None,
                               "couverture_60": round(v[2] / v[0], 3) if v[0] else None} for h, v in par.items()}
        for h in (7, 14):
            tout[h] = [x + y for x, y in zip(tout[h], par[h])]
    ens = {f"{h} j": {"n": v[0], "couverture_80": round(v[1] / v[0], 3) if v[0] else None,
                      "couverture_60": round(v[2] / v[0], 3) if v[0] else None} for h, v in tout.items()}
    return {"series": res, "ensemble": ens, "violations_controle_1": viol1}


def departs_communs(series: dict[str, list[tuple[str, float]]], debut: str = DEBUT) -> list[date]:
    """Tous les 7 jours depuis `debut`, tant que TOUTES les séries ont 31 valeurs avant et une valeur à 15 jours."""
    d0 = max([date.fromisoformat(debut)] + [date.fromisoformat(p[FENETRE][0]) + timedelta(days=1) for p in series.values() if len(p) > FENETRE])
    fin = min(date.fromisoformat(p[-1][0]) for p in series.values())
    out, d = [], d0
    while d + timedelta(days=15) <= fin:
        out.append(d)
        d += timedelta(days=7)
    return out


def sanite() -> dict:
    """Contrôle 3 : la brique en service, recalculée ici sur fred.csv du commit de référence, à la manière du programme
    d'origine (départs propres à chaque actif, depuis max(31e jour, 2018-01-01)), retrouve sa couverture publiée."""
    brut = subprocess.run(["git", "show", f"{REFERENCE_COMMIT}:registre/fred.csv"], capture_output=True, text=True,
                          cwd=ICI, check=True).stdout
    S: dict[str, list] = {}
    for r in csv.DictReader(io.StringIO(brut)):
        if r["serie"] in SERIES_REFERENCE:
            S.setdefault(r["serie"], []).append((r["jour"], float(r["valeur"])))
    tout = {7: [0, 0, 0], 14: [0, 0, 0]}
    for a, pts in S.items():
        pts.sort()
        jours = [j for j, _ in pts]
        d = date.fromisoformat(max(jours[31], DEBUT))
        fin = date.fromisoformat(jours[-1])
        dep = []
        while d + timedelta(days=15) <= fin:
            dep.append(d)
            d += timedelta(days=7)
        m = mesurer({a: pts}, "lognormale", dep, {a: SERIES_REFERENCE[a]})["series"][a]
        for h in (7, 14):
            n = m[f"{h} j"]["n"]
            tout[h][0] += n
            tout[h][1] += round((m[f"{h} j"]["couverture_80"] or 0) * n)
            tout[h][2] += round((m[f"{h} j"]["couverture_60"] or 0) * n)
    obtenu = {h: (v[0], round(v[1] / v[0], 3), round(v[2] / v[0], 3)) for h, v in tout.items()}
    return {"obtenu": {f"{h} j": list(v) for h, v in obtenu.items()},
            "attendu": {f"{h} j": list(v) for h, v in REFERENCE.items()},
            "passe": all(obtenu[h][0] == REFERENCE[h][0] and abs(obtenu[h][1] - REFERENCE[h][1]) <= 0.001
                         and abs(obtenu[h][2] - REFERENCE[h][2]) <= 0.001 for h in (7, 14))}


def principal() -> dict:
    import collecte_actions as ca
    ctl3 = sanite()
    res = {"preenregistrement": "preenregistrements/fourchettes-familles.md", "controle_3_sanite": ctl3, "familles": {}}
    for fam, cfg in FAMILLES.items():
        S = {}
        for s in cfg["series"]:
            pts = fred(s) if cfg["source"] == "fred" else list(ca.cours(s, "2016-06-01"))
            if len(pts) > FENETRE + 30:
                S[s] = sorted(pts)
            time.sleep(2)
        manquantes = [s for s in cfg["series"] if s not in S]
        if manquantes or not S:
            # une série introuvable : famille NON CONCLUE (ni réussite ni échec), sans effet sur les autres familles
            res["familles"][fam] = {"statut": "non conclue (série manquante)", "manquantes": manquantes}
            continue
        dep = departs_communs(S)
        if not dep:
            res["familles"][fam] = {"statut": "non conclue (aucun départ commun)", "manquantes": []}
            continue
        m = mesurer(S, cfg["loi"], dep)
        e = m["ensemble"]
        ok = all(e[f"{h} j"]["couverture_80"] is not None and 0.75 <= e[f"{h} j"]["couverture_80"] <= 0.85
                 and 0.55 <= e[f"{h} j"]["couverture_60"] <= 0.65 for h in (7, 14))
        ns = {(h, m["series"][x][f"{h} j"]["n"]) for x in S for h in (7, 14)}
        ctl2 = len({n for h, n in ns if h == 7}) == 1 and len({n for h, n in ns if h == 14}) == 1
        diag = {x: {"observations_par_an": round(len([1 for j, _ in pts if j >= "2019-01-01" and j < "2025-01-01"]) / 6, 1),
                    "observations_week_end": sum(1 for j, _ in pts if date.fromisoformat(j).weekday() >= 5),
                    "premiere": pts[0][0]} for x, pts in S.items()}
        res["familles"][fam] = {**m, "statut": "conclue", "departs": len(dep), "premier_depart": dep[0].isoformat(),
                                "dernier_depart": dep[-1].isoformat(), "manquantes": [],
                                "controle_1": m["violations_controle_1"] == 0,
                                "controle_1_note": "tenu par construction (seules les valeurs strictement antérieures sont lues), vérifié à chaque fourchette",
                                "controle_2": ctl2, "diagnostic_series": diag, "critere": bool(ok)}
    conclues = {f: v for f, v in res["familles"].items() if v.get("statut") == "conclue"}
    valide = ctl3["passe"] and all(v["controle_1"] and v["controle_2"] for v in conclues.values())
    res["verdict"] = ({f: ("critère atteint" if v.get("critere") else "critère non atteint") if v.get("statut") == "conclue"
                       else v["statut"] for f, v in res["familles"].items()}
                      if valide else "PASSE NON VALIDE (contrôle 3, 1 ou 2 en défaut)")
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def metaux() -> dict:
    """Passe unique de la famille métaux selon l'avenant du 2026-12-18 (mêmes départs, mêmes critères, mêmes contrôles
    1 et 2 ; contrôle 3 relancé tel quel)."""
    import collecte_actions as ca
    ctl3 = sanite()
    S, motifs, we = {}, {}, {}
    for s, src in METAUX_AVENANT["series"].items():
        m_ = []
        brut = sorted(list(ca.cours(s, "2016-06-01")) if src == "twelvedata" else alphavantage(s, m_))
        pts = jours_ouvres(brut)
        we[s] = len(brut) - len(pts)
        if len(pts) > FENETRE + 30:
            S[s] = pts
        else:
            motifs[s] = m_ or [f"{len(pts)} valeurs seulement"]
            print(f"::warning::{s} : {motifs[s]}")
        time.sleep(2)
    res = {"preenregistrement": "preenregistrements/fourchettes-familles.md (avenant métaux du 2026-12-18)",
           "controle_3_sanite": ctl3}
    manquantes = [s for s in METAUX_AVENANT["series"] if s not in S]
    dep = departs_communs(S) if not manquantes else []
    if manquantes:
        res.update({"statut": "non conclue (série manquante)", "manquantes": manquantes, "motifs": motifs,
                    "verdict": "non conclue (série manquante)"})
    elif not dep:
        res.update({"statut": "non conclue (aucun départ commun)", "verdict": "non conclue (aucun départ commun)"})
    else:
        m = mesurer(S, METAUX_AVENANT["loi"], dep)
        e = m["ensemble"]
        ok = all(e[f"{h} j"]["couverture_80"] is not None and 0.75 <= e[f"{h} j"]["couverture_80"] <= 0.85
                 and 0.55 <= e[f"{h} j"]["couverture_60"] <= 0.65 for h in (7, 14))
        ns = {(h, m["series"][x][f"{h} j"]["n"]) for x in S for h in (7, 14)}
        ctl2 = len({n for h, n in ns if h == 7}) == 1 and len({n for h, n in ns if h == 14}) == 1
        valide = ctl3["passe"] and m["violations_controle_1"] == 0 and ctl2
        res.update({**m, "departs": len(dep), "premier_depart": dep[0].isoformat() if dep else None,
                    "dernier_depart": dep[-1].isoformat() if dep else None, "controle_2": ctl2,
                    "controle_1": m["violations_controle_1"] == 0,
                    "diagnostic_series": {x: {"premiere": p[0][0], "derniere": p[-1][0], "observations": len(p),
                                              "observations_par_an": round(len([1 for j, _ in p if "2019-01-01" <= j < "2025-01-01"]) / 6, 1),
                                              "week_ends_retires": we.get(x)} for x, p in S.items()},
                    "verdict": ("critère atteint" if ok else "critère non atteint") if valide
                    else "PASSE NON VALIDE (contrôle 3, 1 ou 2 en défaut)"})
    SORTIE_METAUX.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == "__main__":
    metaux() if "--metaux" in sys.argv else principal()
