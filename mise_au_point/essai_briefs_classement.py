"""Essai « classement contre tour de rôle » (preenregistrements/briefs-classement.md, validé par l'auteur le 2026-12-12 à
16 h 46 ; précisions techniques écrites avant toute donnée). UNE seule passe, à partir du 2026-12-27.
    uv run python mise_au_point/essai_briefs_classement.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import briefs_questions as bq  # noqa: E402

NUITS = ("2026-12-13", "2026-12-26")
SORTIE = Path("registre/briefs-classement.json")
GRAINE, TIRAGES = 20261212, 2000


def bras(b: dict) -> str | None:
    if b.get("famille") == "classement":
        return "classement"
    if not str(b.get("modele", "")).startswith("telephone/"):
        return "tour_de_role"
    return None                                     # articles « en plus » du tour de rôle confiés au téléphone : hors essai


def mesure(lignes: list[tuple[str, str, int]]) -> dict:
    """lignes : (nuit, bras, relié 0/1) → parts, δ, IC par nuits tirées avec remise."""
    nuits = sorted({n for n, _, _ in lignes})
    par = {n: {"classement": [], "tour_de_role": []} for n in nuits}
    for n, b, y in lignes:
        par[n][b].append(y)

    def parts(sel):
        c = [y for n in sel for y in par[n]["classement"]]
        t = [y for n in sel for y in par[n]["tour_de_role"]]
        return (np.mean(c) if c else float("nan")), (np.mean(t) if t else float("nan"))

    pc, pt = parts(nuits)
    rng = np.random.default_rng(GRAINE)
    d = []
    for _ in range(TIRAGES):
        a, b = parts([nuits[i] for i in rng.integers(0, len(nuits), len(nuits))])
        if not (np.isnan(a) or np.isnan(b)):
            d.append(a - b)
    ic = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))] if d else [float("nan")] * 2
    return {"nuits": len(nuits), "briefs_classement": sum(len(par[n]["classement"]) for n in nuits),
            "briefs_tour_de_role": sum(len(par[n]["tour_de_role"]) for n in nuits),
            "part_classement": float(pc), "part_tour_de_role": float(pt), "delta": float(pc - pt), "ic95": ic,
            "gagne": bool(pc - pt > 0 and ic[0] > 0)}


def principal() -> dict:
    import dossier_interne as di
    briefs = [b for b in bq._jsonl(bq.ICI / "briefs" / "journal.jsonl")
              if b.get("statut") == "ok" and NUITS[0] <= str(b.get("jour", "")) <= NUITS[1]]
    cache_q, cache_r = {}, {}
    lignes = []
    for b in briefs:
        br = bras(b)
        if br is None:
            continue
        j = b["jour"]
        if j not in cache_q:
            cache_q[j] = bq.questions_ouvertes(j)
        comps_q = set()
        for q in cache_q[j].values():
            if q["titre"] not in cache_r:
                cache_r[q["titre"]] = di.rattachement(q["titre"])[0]
            comps_q |= set(cache_r[q["titre"]])
        lignes.append((j, br, int(bool(set(b.get("compartiments") or []) & comps_q))))
    R = {"preenregistrement": "preenregistrements/briefs-classement.md", **mesure(lignes)}
    R["verdict"] = ("le classement gagne : bascule, avec la procédure habituelle" if R["gagne"]
                    else "le classement ne gagne pas : on garde le tour de rôle")
    SORTIE.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False, indent=1))
