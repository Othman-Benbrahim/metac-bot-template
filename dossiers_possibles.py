"""Dossiers prêts des questions possibles (2026-12-13, 16 h 40 : « Commence dans l'ordre prévu » — n°1 dossiers prêts,
n°2 taux de base mécaniques notés hors Metaculus, n°3 angles morts vers la chasse aux sources).

Pour chaque possible de la liste du jour, un dossier mécanique, sans modèle : la série du compartiment (dernières
valeurs des périodes closes, extrêmes de deux ans), ses puits de données, les articles du moteur interne (titres et
liens, jamais le texte), la source qui tranchera. Les dossiers des 30 derniers jours sont gardés dans un fichier PRIVÉ
du serveur (~/alphabet/recherche/dossiers-possibles.json : il contient des titres d'articles).

`trouver(titre, dossiers)` rend les dossiers dont un mot-clé figure dans le titre d'une question ; `texte(d)` les met en
forme pour un modèle ; `taux_de_base(...)` (n°2) donne, quand le titre porte un seuil chiffré et que le dossier a une
série, la part des périodes passées où un écart comparable a été franchi.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np

import questions_possibles as qp

JOURS_GARDES, MAXI_TROUVES, N_VALEURS = 30, 3, 12


def fichier() -> Path:
    import recherche_index as ri
    return ri.INDEX.parent / "dossiers-possibles.json"


# ------------------------------------------------------------------ séries
def periodes_closes(serie: list[tuple[str, float]], auj: date) -> tuple[str, list[tuple[str, float]]]:
    import calibrer as cb
    pas = "semaine" if cb.pas_jours(serie) <= 10 else "mois"
    debut = auj - timedelta(days=auj.weekday()) if pas == "semaine" else auj.replace(day=1)
    g = cb.regrouper([(j, v) for j, v in serie if j[:10] < debut.isoformat()], pas)
    return pas, [(k, float(g[k])) for k in sorted(g)]


def resume_serie(adaptateur: str, serie: list[tuple[str, float]], auj: date) -> dict | None:
    try:
        pas, P = periodes_closes(serie, auj)
    except Exception:
        return None
    if len(P) < 3:
        return None
    n2 = 104 if pas == "semaine" else 24
    v2 = [v for _, v in P[-n2:]]
    return {"adaptateur": adaptateur, "pas": pas, "dernieres": [[k, round(v, 4)] for k, v in P[-N_VALEURS:]],
            "min_2ans": round(min(v2), 4), "max_2ans": round(max(v2), 4), "periodes": len(P)}


# ------------------------------------------------------------------ dossiers
def dossier(p: dict, pistes: list[dict], series: dict, auj: date) -> dict:
    d = {k: p.get(k) for k in ("id", "mecanisme", "nom", "mots", "pourquoi", "jusquau", "compartiment", "source_resolution",
                               "puits", "articles_17j")}
    d["date"] = auj.isoformat()
    d["articles"] = pistes[:5]
    nid = p.get("compartiment")
    d["serie"] = resume_serie(*series[nid], auj) if nid in series else None
    return d


def mettre_a_jour(D: dict, L: dict, pistes: dict, series: dict, auj: date) -> dict:
    """D : {id: dossier} ; ajoute ceux du jour (le plus récent l'emporte) et oublie ceux de plus de 30 jours."""
    for p in L.get("possibles") or []:
        D[p["id"]] = dossier(p, pistes.get(p["id"], []), series, auj)
    limite = (auj - timedelta(days=JOURS_GARDES)).isoformat()
    return {k: v for k, v in D.items() if v.get("date", "") >= limite}


def trouver(titre: str, D: dict, avant: str | None = None, maxi: int = MAXI_TROUVES) -> list[dict]:
    """Dossiers dont au moins un mot-clé figure dans le titre (règle questions_possibles.correspond) ; les plus de mots
    trouvés d'abord, puis les plus récents. `avant` : seulement les dossiers écrits avant cette date (pas d'avenir)."""
    notes = []
    for d in D.values():
        if avant and d.get("date", "") >= avant:
            continue
        n = sum(qp.correspond(titre, [m]) for m in d.get("mots") or [])
        if n:
            notes.append((n, d.get("date") or "", d))
    notes.sort(key=lambda x: x[1], reverse=True)    # les plus récents d'abord…
    notes.sort(key=lambda x: x[0], reverse=True)    # …puis, tri stable, les plus de mots trouvés d'abord
    return [d for _, _, d in notes[:maxi]]


def plausible(seuil: float, s: dict | None) -> bool:
    """Le seuil de la question est-il dans l'échelle de la série (entre la moitié du minimum et le double du maximum de
    deux ans) ? Sinon les unités diffèrent probablement : pas de taux de base."""
    if not s:
        return False
    lo, hi = min(s["min_2ans"], s["max_2ans"]), max(s["min_2ans"], s["max_2ans"])
    return (lo / 2 if lo > 0 else lo * 2) <= seuil <= (hi * 2 if hi > 0 else hi / 2)


def texte(d: dict) -> str:
    """Mise en forme pour un modèle (anglais, comme la recherche du bot) ; titres d'articles seulement."""
    L = [f"- Prepared file « {d.get('nom')} » ({d.get('mecanisme')}; written {d.get('date')}): {d.get('pourquoi') or ''}"]
    s = d.get("serie")
    if s:
        L.append(f"  Series {s['adaptateur']} ({s['pas']}ly, closed periods): last values "
                 + ", ".join(f"{k} {v:g}" for k, v in s["dernieres"][-6:])
                 + f"; two-year range {s['min_2ans']:g} to {s['max_2ans']:g}.")
    pu = d.get("puits") or {}
    if pu.get("series") or pu.get("catalogue"):
        L.append("  Other data wells: " + ", ".join([x["adaptateur"] for x in pu.get("series") or []] + list(pu.get("catalogue") or [])))
    for a in d.get("articles") or []:
        L.append(f"  [{a.get('date')}] {a.get('titre')} ({a.get('lien')})")
    if d.get("source_resolution"):
        L.append(f"  Likely resolution source: {d['source_resolution']}")
    return "\n".join(L)


# ------------------------------------------------------------------ n°2 : taux de base mécanique
_NOMBRE = r"\$?\s?(\d[\d,]*(?:\.\d+)?)\s?(%|k|m|bn|b|million|billion|trillion|t)?\b"
_HAUT = re.compile(r"\b(above|over|exceed\w*|at least|more than|higher than|greater than|reach\w*|hit|surpass\w*|top)\s+" + _NOMBRE, re.I)
_BAS = re.compile(r"\b(below|under|less than|lower than|fall(?:s)? (?:below|under)|drop(?:s)? (?:below|under))\s+" + _NOMBRE, re.I)
_MULT = {"k": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "b": 1e9, "billion": 1e9, "t": 1e12, "trillion": 1e12}


def seuil_du_titre(titre: str) -> tuple[float, str] | None:
    """(seuil, sens) lu dans le titre : « above 100 » → (100, '+') ; « below 3% » → (3, '-') ; sinon None."""
    for r, sens in ((_BAS, "-"), (_HAUT, "+")):
        m = r.search(titre or "")
        if m:
            x = float(m.group(2).replace(",", ""))
            u = (m.group(3) or "").lower()
            return x * _MULT.get(u, 1.0), sens
    return None


def taux_de_base(serie: list[tuple[str, float]], seuil: float, sens: str, horizon_jours: int, auj: date) -> dict | None:
    """Part des fenêtres passées de même longueur où, partant de la dernière valeur close, la variation observée aurait
    franchi le seuil (variations relatives si la série est toujours positive, sinon absolues). Sans modèle."""
    try:
        pas, P = periodes_closes(serie, auj)
    except Exception:
        return None
    v = np.array([x for _, x in P], dtype=float)
    k = max(1, math.ceil(horizon_jours / (7 if pas == "semaine" else 30)))
    if len(v) < k + 24:
        return None
    dernier = v[-1]
    if (v > 0).all():
        fin = dernier * (v[k:] / v[:-k])
    else:
        fin = dernier + (v[k:] - v[:-k])
    p = float(np.mean(fin >= seuil)) if sens == "+" else float(np.mean(fin <= seuil))
    n = len(fin)
    p = (p * n + 0.5) / (n + 1)                     # jamais 0 ni 1 (correction d'une demi-observation)
    return {"probabilite": round(p, 4), "fenetres": n, "periodes_horizon": k, "pas": pas, "dernier": round(float(dernier), 4)}


def lire() -> dict:
    try:
        return json.loads(fichier().read_text(encoding="utf-8")).get("dossiers", {})
    except (OSError, ValueError):
        return {}


def archives() -> Path:
    return fichier().parent / "dossiers-archive"


def ecrire(D: dict, auj: date) -> None:
    fichier().write_text(json.dumps({"date": auj.isoformat(), "dossiers": D}, ensure_ascii=False), encoding="utf-8")
    # 2026-12-15 : copie datée de l'état du jour. Un dossier réécrit prend la date du jour, ce qui empêchait de prouver
    # qu'il existait avant une question (le banc ne trouvait plus rien) : le banc lit l'état d'un jour ANTÉRIEUR.
    a = archives()
    a.mkdir(parents=True, exist_ok=True)
    (a / f"{auj.isoformat()}.json").write_text(json.dumps(D, ensure_ascii=False), encoding="utf-8")
    limite = (auj - timedelta(days=JOURS_GARDES)).isoformat()
    for f in a.glob("20*.json"):
        if f.stem < limite:
            f.unlink()


def etat_avant(jour: str, dossier: Path | None = None) -> dict:
    """Dossiers tels qu'ils étaient au dernier jour archivé STRICTEMENT avant `jour` ({} s'il n'y en a pas)."""
    a = dossier or archives()
    fs = sorted(f for f in a.glob("20*.json") if f.stem < jour) if a.exists() else []
    if not fs:
        return {}
    try:
        return json.loads(fs[-1].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
