"""Lecture, version 3 (preenregistrements/lecture-v3.md, 2026-12-02).

    python banc_lecture_v3.py entrainer   # toutes les étiquettes existantes ; validation croisée ; modèle figé ensuite
    python banc_lecture_v3.py aveugle D   # fichiers du test pour le contrôleur (sans les afficher)
    python banc_lecture_v3.py test        # un seul passage ; registre/banc-lecture-v3.json
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import banc_lecture_petit_modele as b1
import banc_lecture_syntaxe as bs
import lecture_petit_modele as pm

R = Path("registre")
MODELE3 = R / "lecture-petit-modele-v3.pkl"
ECH = R / "reprise3-lecture-echantillon.json"
CTRL = R / "reprise3-lecture-controleur.json"
SORTIE = R / "banc-lecture-v3.json"


def donnees() -> dict:
    D = bs.donnees()
    E = json.loads((R / "syntaxe-test-echantillon.json").read_text(encoding="utf-8"))
    C = json.loads((R / "syntaxe-test-controleur.json").read_text(encoding="utf-8"))
    vis = lambda x: {**b1._q(x["question"], x.get("resolution_criteria") or "", x.get("background")), "jeu": x.get("jeu")}
    cs = {c["id"]: c for c in C["seuil"]}
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    D["seuil"] += [{"origine": "marches", "q": vis(x), **{k: cs[x["id"]].get(k) for k in ("seuil", "sens", "unite")}}
                   for x in E["seuil"]]
    D["date"] += [{"origine": "marches", "q": vis(x), "echeance": cd[x["id"]]} for x in E["date_limite"]]
    return D


def entrainer() -> int:
    D = donnees()
    pm.SYNTAXE["active"] = pm.AUCUN["active"] = pm.V3["active"] = True
    # choix de développement (validation croisée) : le seuil gagne à toutes les données ; la date, aux seules
    # questions de type Metaculus (les marchés écrivent des dates sans année et dégradent le choix)
    m = pm.entrainer(D["seuil"], [e for e in D["date"] if e["origine"] != "marches"])
    MODELE3.write_bytes(pickle.dumps(m))
    print(json.dumps({"exemples": {k: len(v) for k, v in D.items()},
                      **{k: {kk: vv for kk, vv in v.items() if kk != "modele"} for k, v in m.items()
                         if isinstance(v, dict) and k in ("seuil", "date")}}, ensure_ascii=False, indent=1))
    return 0


def aveugle(d: Path) -> int:
    E = json.loads(ECH.read_text(encoding="utf-8"))
    for champ in ("seuil", "date_limite"):
        out = [{"n": i, "id": x["id"], "question": x["question"],
                "criteres": ((x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""))[:1800],
                "contexte": (x.get("background") or "")[:600]} for i, x in enumerate(E[champ], 1)]
        (d / f"v3-{champ}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{champ} : {len(out)} questions")
    return 0


def test() -> int:
    m = pickle.loads(MODELE3.read_bytes())
    E = json.loads(ECH.read_text(encoding="utf-8"))
    C = json.loads(CTRL.read_text(encoding="utf-8"))
    vis = lambda x: b1._q(x["question"], (x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""),
                          x.get("background"))
    cs = {c["id"]: c for c in C["seuil"]}
    lus = {x["id"]: pm.lire(vis(x), m) for x in E["seuil"]}
    res = {}
    for champ in ("seuil", "sens", "unite"):
        res[champ] = b1._noter([(lus[i].get(champ), cs[i].get(champ)) for i in lus],
                               (lambda a, b: pm._juste_seuil(a, b)) if champ == "seuil" else (lambda a, b: a == b))
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    res["date_limite"] = b1._noter([(pm.lire(vis(x), m).get("date_limite"), cd[x["id"]]) for x in E["date_limite"]],
                                   lambda a, b: abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= 1)
    out = {"champs": res, "meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                   "n_seuil": len(E["seuil"]), "n_date": len(E["date_limite"])}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    mode = sys.argv[1]
    raise SystemExit(entrainer() if mode == "entrainer" else aveugle(Path(sys.argv[2])) if mode == "aveugle" else test())
