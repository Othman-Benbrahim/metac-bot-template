"""Lecture par la syntaxe (preenregistrements/lecture-syntaxe.md, 2026-12-02).

    python banc_lecture_syntaxe.py entrainer   # version 2 (traits syntaxiques) ; compare à la version 1 en validation croisée
    python banc_lecture_syntaxe.py aveugle D   # fichiers du test pour le contrôleur
    python banc_lecture_syntaxe.py test        # un seul passage ; registre/banc-lecture-syntaxe.json
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import banc_lecture_petit_modele as b1
import lecture_petit_modele as pm

R = Path("registre")
MODELE2 = R / "lecture-petit-modele-v2.pkl"
ECH = R / "syntaxe-test-echantillon.json"
CTRL = R / "syntaxe-test-controleur.json"
SORTIE = R / "banc-lecture-syntaxe.json"
CIBLE = R / "lecture-syntaxe-cible.json"       # exactitude visée par champ (règle du § 1)


def donnees() -> dict:
    D = json.loads((R / "lecture-petit-modele-entrainement.json").read_text(encoding="utf-8"))
    E = json.loads((R / "reprise2-lecture-echantillon.json").read_text(encoding="utf-8"))
    C = json.loads((R / "reprise2-lecture-controleur.json").read_text(encoding="utf-8"))
    vis = lambda x: b1._q(x["question"], (x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""),
                          x.get("background"))
    cs = {c["id"]: c for c in C["seuil"]}
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    D["seuil"] += [{"origine": "reprise2", "q": vis(x), **{k: cs[x["id"]].get(k) for k in ("seuil", "sens", "unite")}}
                   for x in E["seuil"]]
    D["date"] += [{"origine": "reprise2", "q": vis(x), "echeance": cd[x["id"]]} for x in E["date_limite"]]
    return D


def entrainer() -> int:
    D = donnees()
    cible = json.loads(CIBLE.read_text(encoding="utf-8")) if CIBLE.exists() else {}
    pm.EXACTITUDE_CIBLE = cible.get("tau_cible", 0.96)
    pm.SYNTAXE["active"] = False
    v1 = pm.entrainer(D["seuil"], D["date"])
    pm.SYNTAXE["active"] = True
    pm.AUCUN["active"] = True                    # candidat « pas de seuil » appris (développement, 2026-12-02)
    v2 = pm.entrainer(D["seuil"], D["date"])
    MODELE2.write_bytes(pickle.dumps(v2))
    resume = lambda m: {k: {kk: vv for kk, vv in v.items() if kk not in ("modele",)} for k, v in m.items()
                        if isinstance(v, dict)}
    print(json.dumps({"exemples": {k: len(v) for k, v in D.items()}, "v1": resume(v1), "v2": resume(v2)},
                     ensure_ascii=False, indent=1))
    return 0


def aveugle(d: Path) -> int:
    E = json.loads(ECH.read_text(encoding="utf-8"))
    for champ in ("seuil", "date_limite"):
        out = [{"n": i, "id": x["id"], "question": x["question"], "criteres": (x.get("resolution_criteria") or "")[:1800],
                "contexte": (x.get("background") or "")[:600]} for i, x in enumerate(E[champ], 1)]
        (d / f"syntaxe-{champ}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{champ} : {len(out)} questions")
    return 0


def test() -> int:
    m = pickle.loads(MODELE2.read_bytes())
    E = json.loads(ECH.read_text(encoding="utf-8"))
    C = json.loads(CTRL.read_text(encoding="utf-8"))
    cible = json.loads(CIBLE.read_text(encoding="utf-8")) if CIBLE.exists() else {}
    vis = lambda x: b1._q(x["question"], x.get("resolution_criteria") or "", x.get("background"))
    cs = {c["id"]: c for c in C["seuil"]}
    lus = {x["id"]: pm.lire(vis(x), m) for x in E["seuil"]}
    res = {}
    for champ in ("seuil", "sens", "unite"):
        res[champ] = b1._noter([(lus[i].get(champ), cs[i].get(champ)) for i in lus],
                               (lambda a, b: pm._juste_seuil(a, b)) if champ == "seuil" else (lambda a, b: a == b))
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    res["date_limite"] = b1._noter([(pm.lire(vis(x), m).get("date_limite"), cd[x["id"]]) for x in E["date_limite"]],
                                   lambda a, b: abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= 1)
    for champ, r in res.items():                 # règle du § 1 : critère relatif à l'accord entre contrôleurs
        seuil_exa = cible.get("exactitude_requise", {}).get(champ, 0.95)
        r["exactitude_requise"] = seuil_exa
        r["atteint"] = bool(r["exactitude"] is not None and r["exactitude"] >= seuil_exa and r["taux_reponse"] and
                            r["taux_reponse"] >= 0.90)
    out = {"champs": res, "meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                   "n_seuil": len(E["seuil"]), "n_date": len(E["date_limite"])}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    mode = sys.argv[1]
    raise SystemExit(entrainer() if mode == "entrainer" else aveugle(Path(sys.argv[2])) if mode == "aveugle" else test())
