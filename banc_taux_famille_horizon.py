"""Taux de base par famille et par horizon (preenregistrements/taux-base-famille-horizon.md, 2026-12-02).

    python banc_taux_famille_horizon.py      # un seul passage ; registre/banc-taux-famille-horizon.json
Aucun modèle, aucun coût.
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone  # noqa
from pathlib import Path

import familles_situation as fs

CORPUS = Path("registre/jugement-questions.jsonl")
SORTIE = Path("registre/banc-taux-famille-horizon.json")
ECHEANCE_MAX = "2026-11-01"      # amendement 1 : cohortes complètes (biais de survie à la résolution)
F2 = {"conflit_escalade", "accord_conflit", "maintien", "rencontre", "accord_general", "sport",
      "distinction_classement"}
K = 20
GRAINE = 20261202


def tranche(h) -> str:
    if not isinstance(h, (int, float)):
        return "inconnu"
    return "≤14" if h <= 14 else "15-60" if h <= 60 else "61-180" if h <= 180 else "181-365" if h <= 365 else ">365"


def famille(t: str) -> str:
    f = fs.familles(t)
    return f[0] if f else "sans"


def perte(p: float, y: int) -> float:
    return -math.log(p if y else 1 - p)


def borne(p: float) -> float:
    return min(0.98, max(0.02, p))


def main() -> int:
    vus, L = set(), []
    for l in CORPUS.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        if x.get("issue") not in (0, 1) or (x["source"], x["id"]) in vus:
            continue
        if not isinstance(x.get("horizon"), (int, float)):
            continue
        from datetime import date as _d, timedelta as _td
        if (_d.fromisoformat(x["jeu"]) + _td(days=int(x["horizon"]))).isoformat() > ECHEANCE_MAX:
            continue
        vus.add((x["source"], x["id"]))
        L.append({**x, "fam": famille(x["titre"]), "tr": tranche(x.get("horizon"))})
    L.sort(key=lambda x: x["jeu"])
    dev = [x for x in L if x["jeu"] < "2026-01-01"]
    test = [x for x in L if x["jeu"] >= "2026-01-01"]
    # apprentissage
    glob = sum(x["issue"] for x in dev) / len(dev)
    src, fam, case = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for x in dev:
        for d, k in ((src, x["source"]), (fam, x["fam"]), (case, (x["fam"], x["tr"]))):
            d[k][0] += x["issue"]; d[k][1] += 1
    def p_fam(f):
        o, n = fam.get(f, (0, 0))
        return (o + K * glob) / (n + K)
    def p_case(f, t):
        o, n = case.get((f, t), (0, 0))
        return borne((o + K * p_fam(f)) / (n + K))
    def p_src(s):
        o, n = src.get(s, (0, 0))
        return borne(o / n if n else glob)
    lignes = [{"fam": x["fam"], "src": x["source"], "y": x["issue"],
               "proc": perte(p_case(x["fam"], x["tr"]), x["issue"]),
               "ref": perte(p_src(x["source"]), x["issue"]),
               "fam_seule": perte(borne(p_fam(x["fam"])), x["issue"])} for x in test]

    def bilan(sous: list[dict]) -> dict:
        if not sous:
            return {"n": 0}
        d = [s["proc"] - s["ref"] for s in sous]
        h = random.Random(GRAINE)
        boot = sorted(sum(h.choice(d) for _ in d) / len(d) for _ in range(2000))
        return {"n": len(sous), "oui": round(sum(s["y"] for s in sous) / len(sous), 3),
                "perte_procedure": round(sum(s["proc"] for s in sous) / len(sous), 4),
                "perte_reference": round(sum(s["ref"] for s in sous) / len(sous), 4),
                "perte_famille_seule": round(sum(s["fam_seule"] for s in sous) / len(sous), 4),
                "ecart": round(sum(d) / len(d), 4), "ic95": [round(boot[49], 4), round(boot[1949], 4)]}

    f2 = [s for s in lignes if s["fam"] in F2]
    res = {"meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "mise_au_point": len(dev),
                    "test": len(test), "part_oui_mise_au_point": round(glob, 3)},
           "principal_famille2": bilan(f2), "confirmation_tout": bilan(lignes),
           "par_source": {s: bilan([l for l in lignes if l["src"] == s]) for s in sorted({l["src"] for l in lignes})},
           "par_famille": {f: bilan([l for l in lignes if l["fam"] == f]) for f in sorted({l["fam"] for l in lignes})}}
    p, c = res["principal_famille2"], res["confirmation_tout"]
    res["atteint"] = bool(p["n"] and p["ecart"] < 0 and p["ic95"][1] < 0 and c["ecart"] < 0)
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("meta", "principal_famille2", "confirmation_tout", "atteint")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
