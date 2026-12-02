"""Banc : mécanique + petit modèle (preenregistrements/lecture-mecanique-distillation.md, 2026-12-02).

    python banc_lecture_petit_modele.py entrainer   # assemble l'entraînement, valide, écrit le modèle (figé par commit)
    python banc_lecture_petit_modele.py aveugle D   # fichiers du test pour le contrôleur (sans les afficher)
    python banc_lecture_petit_modele.py test        # un seul passage ; registre/banc-lecture-petit-modele.json
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import lecture_petit_modele as pm

R = Path("registre")
ENTR = R / "lecture-petit-modele-entrainement.json"      # étiquettes d'entraînement du contrôleur, assemblées
ECH2 = R / "reprise2-lecture-echantillon.json"
CTRL2 = R / "reprise2-lecture-controleur.json"
SORTIE = R / "banc-lecture-petit-modele.json"


def _q(question: str, criteres: str, contexte: str = "") -> dict:
    return {"question": question, "resolution_criteria": criteres or "", "background": contexte or ""}


def assembler(scratch: Path) -> dict:
    """Entraînement = test de la reprise (156 + 340), ancien test des seuils (274), nouvelles séries (300 + 300)."""
    seuil, dates = [], []
    E = json.loads((R / "reprise-lecture-echantillon.json").read_text(encoding="utf-8"))
    C = json.loads((R / "reprise-lecture-controleur.json").read_text(encoding="utf-8"))
    cs = {c["id"]: c for c in C["seuil"]}
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    vis = lambda x: _q(x["question"], (x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""),
                       x.get("background"))
    for x in E["seuil"]:
        c = cs[x["id"]]
        seuil.append({"origine": "reprise", "q": vis(x), **{k: c.get(k) for k in ("seuil", "sens", "unite")}})
    for x in E["date_limite"]:
        dates.append({"origine": "reprise", "q": vis(x), "echeance": cd[x["id"]]})
    P = {x["id"]: x for x in map(json.loads, (R / "banc-seuils-professeur.jsonl").read_text(encoding="utf-8").splitlines())}
    crit = lambda x: " ".join(str(x.get(k) or "") for k in ("market_info_resolution_criteria", "resolution_criteria")
                              if str(x.get(k) or "") not in ("", "N/A"))
    for c in json.loads((R / "banc-seuils-controleur.json").read_text(encoding="utf-8")):
        x = P[c["id"]]
        seuil.append({"origine": "seuils-ancien-test", "q": _q(x["question"], crit(x)),
                      **{k: c.get(k) for k in ("seuil", "sens", "unite")}})
    for nom, liste, cle in (("entr-seuil", seuil, None), ("entr-date", dates, None)):
        src = {x["id"]: x for x in json.loads((scratch / f"{nom}.json").read_text(encoding="utf-8"))}
        for c in json.loads((scratch / f"{nom}-etiquettes.json").read_text(encoding="utf-8")):
            x = src[c["id"]]
            q = _q(x["question"], x.get("criteres"), x.get("contexte"))
            if nom == "entr-seuil":
                liste.append({"origine": nom, "q": q, **{k: c.get(k) for k in ("seuil", "sens", "unite")}})
            else:
                liste.append({"origine": nom, "q": q, "echeance": c.get("echeance")})
    return {"seuil": seuil, "date": dates}


def entrainer() -> int:
    D = json.loads(ENTR.read_text(encoding="utf-8"))
    m = pm.entrainer(D["seuil"], D["date"])
    pm.sauver(m)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "modele"} for k, v in m.items()}, ensure_ascii=False))
    return 0


def aveugle(d: Path) -> int:
    E = json.loads(ECH2.read_text(encoding="utf-8"))
    for champ in ("seuil", "date_limite"):
        out = [{"n": i, "id": x["id"], "question": x["question"],
                "criteres": ((x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""))[:1800],
                "contexte": (x.get("background") or "")[:600]} for i, x in enumerate(E[champ], 1)]
        (d / f"reprise2-{champ}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{champ} : {len(out)} questions")
    return 0


def _noter(paires, juste) -> dict:
    n = rendus = justes = fp = 0
    for lu, vrai in paires:
        if vrai is None:
            fp += lu is not None
            continue
        n += 1
        if lu is not None:
            rendus += 1
            justes += bool(juste(lu, vrai))
    exa = justes / (rendus + fp) if rendus + fp else None
    return {"n_avec_valeur": n, "rendus": rendus, "justes": justes, "faux_positifs": fp,
            "exactitude": round(exa, 4) if exa is not None else None, "taux_reponse": round(rendus / n, 4) if n else None,
            "atteint": bool(exa is not None and exa >= 0.95 and n and rendus / n >= 0.90)}


def test() -> int:
    m = pm.charger()
    E = json.loads(ECH2.read_text(encoding="utf-8"))
    C = json.loads(CTRL2.read_text(encoding="utf-8"))
    vis = lambda x: _q(x["question"], (x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""),
                       x.get("background"))
    cs = {c["id"]: c for c in C["seuil"]}
    lus = {x["id"]: pm.lire(vis(x), m) for x in E["seuil"]}
    res = {}
    for champ in ("seuil", "sens", "unite"):
        res[champ] = _noter([(lus[i].get(champ), cs[i].get(champ)) for i in lus],
                            (lambda a, b: pm._juste_seuil(a, b)) if champ == "seuil" else (lambda a, b: a == b))
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    res["date_limite"] = _noter([(pm.lire(vis(x), m).get("date_limite"), cd[x["id"]]) for x in E["date_limite"]],
                                lambda a, b: abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= 1)
    out = {"champs": res, "meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                   "n_seuil": len(E["seuil"]), "n_date": len(E["date_limite"])}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "assembler":
        ENTR.write_text(json.dumps(assembler(Path(sys.argv[2])), ensure_ascii=False), encoding="utf-8")
        raise SystemExit(0)
    raise SystemExit({"entrainer": entrainer, "test": test}[mode]() if mode != "aveugle" else aveugle(Path(sys.argv[2])))
