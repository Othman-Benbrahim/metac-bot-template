"""Étiquetage des titres de l'index (étape 2 de la feuille de route de l'auteur, 2026-12-02, 19 h 40).

Chaque titre gardé par l'index (version 2) reçoit : ses compartiments (termes du lexique de lecteur-local reconnus dans
le titre) et sa famille de situation (`familles_situation.familles`, la même grille que les questions du bot).
Chaque source reçoit un profil : nombre de titres, familles et compartiments couverts.

    python index_etiquetage.py etiqueter <lexique> <index.pkl>   # étiquettes et profils
    python index_etiquetage.py echantillon                        # 200 titres étiquetés pour le contrôleur
    python index_etiquetage.py noter                              # un seul passage (preenregistrements/etiquetage-index.md)
"""
from __future__ import annotations

import json
import pickle
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import familles_situation as fs
import index_recherche as ir

D = Path("registre/index-prototype")
GRAINE = 20261210


def etiqueteur(chemin_lexique: str):
    t2c, _ = ir.lexique(Path(chemin_lexique))
    lex = {ir.normaliser(k): v for k, v in t2c.items() if len(k) > 3}
    maxn = max(len(k.split()) for k in lex)

    def etiqueter(titre: str) -> dict:
        w = ir.normaliser(titre).split()
        cs, termes = set(), set()
        for n in range(1, min(maxn, len(w)) + 1):
            for i in range(len(w) - n + 1):
                g = " ".join(w[i:i + n])
                if g in lex:
                    cs |= lex[g]
                    termes.add(g)
        f = fs.familles(titre)
        return {"compartiments": sorted(cs), "termes": sorted(termes), "famille": f[0] if f else None}
    return etiqueter


def etiqueter(chemin_lexique: str, chemin_index: str) -> int:
    I = pickle.loads(Path(chemin_index).read_bytes())
    et = etiqueteur(chemin_lexique)
    profils = defaultdict(lambda: {"titres": 0, "familles": Counter(), "compartiments": Counter()})
    with (D / "etiquettes.jsonl").open("w", encoding="utf-8") as f:
        for x in I.T:
            e = et(x["titre"])
            f.write(json.dumps({"url": x["url"], "domaine": x["domaine"], **e}, ensure_ascii=False) + "\n")
            p = profils[x["domaine"]]
            p["titres"] += 1
            if e["famille"]:
                p["familles"][e["famille"]] += 1
            p["compartiments"].update(c.split(":")[0] for c in e["compartiments"])
    out = {d: {"titres": p["titres"], "familles": dict(p["familles"].most_common(8)),
               "compartiments": dict(p["compartiments"].most_common(8))} for d, p in profils.items()}
    (D / "profils-sources.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(I.T)} titres étiquetés ; {len(out)} profils de sources")
    return 0


def echantillon() -> int:
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    E = [json.loads(l) for l in (D / "etiquettes.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    E = [e for e in E if e["compartiments"] or e["famille"]]
    tir = random.Random(GRAINE).sample(E, 200)
    aveugle = [{"n": i, "titre": titres[e["url"]], "domaine": e["domaine"],
                "compartiments_proposes": e["compartiments"], "famille_proposee": e["famille"],
                "termes_reconnus": e["termes"]} for i, e in enumerate(tir, 1)]
    (D / "etiquetage-echantillon.json").write_text(json.dumps(aveugle, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"200 titres tirés parmi {len(E)} étiquetés")
    return 0


def noter() -> int:
    J = json.loads((D / "etiquetage-jugements.json").read_text(encoding="utf-8"))
    c_j = c_n = f_j = f_n = t_ok = 0
    for x in J:
        for c in x.get("compartiments") or []:
            c_n += 1
            c_j += bool(c["juste"])
        if x.get("famille") is not None:
            f_n += 1
            f_j += bool(x["famille"]["juste"])
        t_ok += bool(x.get("titre_bien_classe"))
    res = {"compartiments": {"jugés": c_n, "justes": c_j, "justesse": round(c_j / c_n, 4) if c_n else None},
           "familles": {"jugées": f_n, "justes": f_j, "justesse": round(f_j / f_n, 4) if f_n else None},
           "titres_bien_classes": round(t_ok / len(J), 4), "n_titres": len(J),
           "passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    res["atteint"] = {"compartiments": bool(res["compartiments"]["justesse"] and res["compartiments"]["justesse"] >= 0.85),
                      "familles": bool(res["familles"]["justesse"] and res["familles"]["justesse"] >= 0.85)}
    (D / "etiquetage-resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    m = sys.argv[1]
    raise SystemExit(etiqueter(sys.argv[2], sys.argv[3]) if m == "etiqueter" else echantillon() if m == "echantillon"
                     else noter())
