"""Banc de la date limite (preenregistrements/lecture-regles-famille1.md, amendement 2, 2026-12-02).

Vérité : date de résolution prévue de l'API Metaculus (registre/metaculus-echeances.json). Juste si l'écart est d'au
plus 1 jour. Développement : questions dont le premier jeu est antérieur à 2026 ; test : questions apparues en 2026.
L'extracteur ne lit que question, critères et contexte (jamais la vérité ni la prévision de la communauté).

    python banc_echeances.py dev [--cache F]    # regarder et ajuster
    python banc_echeances.py test [--cache F]   # un seul passage, registre/banc-echeances.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import date, datetime, timezone
from pathlib import Path

import lecture_regles as lr

VERITE = Path("registre/metaculus-echeances.json")
SORTIE = Path("registre/banc-echeances.json")
CONTROLEUR = {"test": Path("registre/banc-echeances-controleur.json"),        # amendement 3 : vérité du contrôleur
              "dev": Path("registre/banc-echeances-controleur-dev.json")}
VISIBLE = ("question", "resolution_criteria", "background", "market_info_resolution_criteria")


async def textes(ids: set[str]) -> dict[str, dict]:
    import banc_forecastbench as fb
    out: dict[str, dict] = {}
    for j in sorted(fb.jeux_candidats(date.today(), date(2024, 7, 1), n_max=80)):
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        except Exception:
            continue
        for q in qs.get("questions", []):
            if q.get("source") == "metaculus" and isinstance(q.get("id"), str) and q["id"] in ids and q["id"] not in out:
                out[q["id"]] = {k: q.get(k) for k in VISIBLE}
    return out


def charger(cache: Path | None) -> list[dict]:
    V = json.loads(VERITE.read_text(encoding="utf-8"))["questions"]
    if cache and cache.exists():
        T = json.loads(cache.read_text(encoding="utf-8"))
    else:
        T = asyncio.run(textes(set(V)))
        if cache:
            cache.write_text(json.dumps(T, ensure_ascii=False), encoding="utf-8")
    L = []
    for pid, v in V.items():
        if "erreur" in v or not v.get("resolution_prevue") or pid not in T:
            continue
        L.append({"id": pid, "partie": "test" if v["premier_jeu"] >= "2026-01-01" else "dev",
                  "vrai": v["resolution_prevue"], **T[pid]})
    return L


def jour_vrai(iso: str) -> date:
    """Jour de l'échéance : une heure tardive (≥ 20 h UTC) désigne le lendemain à minuit, heure d'Europe ou d'Asie."""
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.date()


def juste(lu: str, vrai: str) -> bool:
    return abs((date.fromisoformat(lu) - jour_vrai(vrai)).days) <= 1


def avec_controleur(L: list[dict], partie: str) -> list[dict]:
    """Remplace la date Metaculus par l'échéance du contrôleur (null = pas d'échéance) ; garde les seules questions
    étiquetées."""
    C = {c["id"]: c.get("echeance") for c in json.loads(CONTROLEUR[partie].read_text(encoding="utf-8"))}
    return [{**x, "vrai": C[x["id"]]} for x in L if x["id"] in C]


def evaluer(L: list[dict], exemples: int = 0) -> dict:
    n = rendus = justes = 0
    err, abst = [], []
    faux_positifs = 0
    for x in L:
        lu = lr.date_limite({k: x.get(k) for k in VISIBLE})
        if x["vrai"] is None:                       # pas d'échéance selon la vérité : une date rendue est fausse
            if lu is not None:
                faux_positifs += 1
                if len(err) < exemples:
                    err.append({"q": (x["question"] or "")[:160], "lu": lu, "vrai": None})
            continue
        n += 1
        if lu is None:
            if len(abst) < exemples:
                abst.append({"q": (x["question"] or "")[:160], "vrai": x["vrai"][:10]})
            continue
        rendus += 1
        if juste(lu, x["vrai"]):
            justes += 1
        elif len(err) < exemples:
            err.append({"q": (x["question"] or "")[:160], "lu": lu, "vrai": x["vrai"][:10]})
    exa = justes / (rendus + faux_positifs) if (rendus + faux_positifs) else None
    r = {"n": n, "rendus": rendus, "justes": justes, "faux_positifs": faux_positifs, "exactitude": round(exa, 4) if exa is not None else None,
         "taux_reponse": round(rendus / n, 4) if n else None}
    r["atteint"] = bool(exa is not None and exa >= 0.95 and rendus / n >= 0.90)
    if exemples:
        r["erreurs"], r["abstentions"] = err, abst
    return r


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("dev", "test"))
    a.add_argument("--cache", type=Path, default=None)
    a.add_argument("--exemples", type=int, default=40)
    o = a.parse_args()
    L = [x for x in charger(o.cache) if x["partie"] == o.mode]
    if CONTROLEUR[o.mode].exists():
        L = avec_controleur(L, o.mode)
    elif o.mode == "test":
        raise SystemExit("vérité du contrôleur absente (amendement 3)")
    if o.mode == "dev":
        print(json.dumps(evaluer(L, o.exemples), ensure_ascii=False, indent=1))
    else:
        r = evaluer(L, exemples=15)
        r["meta"] = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
        SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in r.items() if k not in ("erreurs", "abstentions")}, ensure_ascii=False, indent=1))
