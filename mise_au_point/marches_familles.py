"""Essai préenregistré marches-familles (preenregistrements/marches-familles.md, validé le 2026-12-11 à 12 h 16).
Une seule passe : registre/marches-familles.json n'est jamais réécrit.

    uv run python mise_au_point/marches_familles.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from mise_au_point import marches_bots as mb  # noqa: E402
from mise_au_point import marches_bots_combinaisons as mc  # noqa: E402
from mise_au_point import marches_largeur as ml  # noqa: E402


def familles(nom: str) -> dict[str, list[tuple[tuple, tuple]]]:
    F = {"tendance": [((f"tendance_{k}",), ()) for k in mc.FENETRES_TENDANCE],
         "ciblage_flux": [((f"cible_vol_{L}",), ()) for L in mc.FENETRES_VOL],
         "ventes_forcees": [((), (f"ventes_forcees_{L}",)) for L in mc.FENETRES_VOL]}
    if nom == "NASDAQCOM":
        F["reequilibrage"] = [(("reequilibrage",), ())]
    if nom in mb.FINANCEMENT:
        F["financement"] = [(("financement",), ()), ((), ("financement",))]
    return F


def categorie(nom: str) -> dict:
    s = mb.Serie(nom)
    V = mc.variables(s)
    r0, s0, e0 = mc.PERIODES[nom]
    j = s.jours
    fit = np.array([(r0 <= j[i] < s0) and (i + 5 < len(j) and j[i + 5] < s0) for i in range(len(j))])
    nu = {}
    for h in ml.HORIZONS:
        z = [math.log(o["s_fin"] / s.P[i]) / (sd * math.sqrt(s.N * h / 365))
             for i, hh, o, sd in mc.departs(s, r0, s0, s0) if hh == h]
        nu[h] = ml.nu_ajuster(np.array(z))
    D_sel, D_ep = mc.departs(s, s0, e0, e0), mc.departs(s, e0, None, None)
    out = {}
    for fam, variantes in familles(nom).items():
        notes = []
        for v in variantes:
            d, m = mc.regler(s, V, v, fit)
            notes.append((float(np.mean([e[1] for e in mc.ecarts(s, D_sel, nu, d, m)])), v))
        notes.sort(key=lambda x: x[0])
        best = notes[0][1]
        d, m = mc.regler(s, V, best, fit)
        out[fam] = {"variante": {"direction": list(best[0]), "agitation": list(best[1])},
                    "delta_selection": notes[0][0], "epreuve": mc.tirer(mc.ecarts(s, D_ep, nu, d, m))}
    return out


def calculer() -> dict:
    C = {nom: categorie(nom) for nom in mc.PERIODES}
    H = ml.holm({f"{c}|{f}": v["epreuve"]["p"] for c, F in C.items() for f, v in F.items()})
    for c, F in C.items():
        for f, v in F.items():
            e = v["epreuve"]
            v["p_holm"] = H[f"{c}|{f}"]
            v["pertinente"] = bool(e["delta"] < 0 and e["ic"][1] < 0 and v["p_holm"] < 0.05)
    return {"preenregistrement": "preenregistrements/marches-familles.md", "tests": sum(len(F) for F in C.values()),
            "categories": C}


def ecrire(R: dict) -> None:
    f = mb.REG / "marches-familles.json"
    if f.exists():
        raise SystemExit("registre/marches-familles.json existe déjà : une seule passe (préenregistrement).")
    f.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    from datetime import datetime, timezone
    R = calculer()
    R["calcule"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ecrire(R)
    for c, F in R["categories"].items():
        for f, v in F.items():
            print(c, f, v["variante"], round(v["epreuve"]["delta"], 6), v["epreuve"]["ic"], v["p_holm"], v["pertinente"])
