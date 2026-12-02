"""Nouveau test de lecture : seuil, sens, unité et date limite (preenregistrements/lecture-reprise-seuil-echeance.md).

    python banc_reprise_lecture.py aveugle   # fichiers pour le contrôleur (sans afficher les questions)
    python banc_reprise_lecture.py test      # un seul passage, registre/banc-reprise-lecture.json

Entrées : registre/reprise-lecture-echantillon.json (tirage), registre/reprise-lecture-controleur.json (étiquettes
{"seuil": [{id, seuil, sens, unite}], "date_limite": [{id, echeance}]}).
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import lecture_regles as lr
from banc_seuils import juste as juste_seuil

ECH = Path("registre/reprise-lecture-echantillon.json")
CTRL = Path("registre/reprise-lecture-controleur.json")
SORTIE = Path("registre/banc-reprise-lecture.json")


def visible(x: dict) -> dict:
    """Ce que voit l'extracteur : titre, critères (avec les précisions), contexte."""
    return {"question": x["question"], "resolution_criteria": (x.get("resolution_criteria") or "") + "\n" +
            (x.get("fine_print") or ""), "background": x.get("background") or ""}


def aveugle(dossier: Path) -> int:
    E = json.loads(ECH.read_text(encoding="utf-8"))
    for champ in ("seuil", "date_limite"):
        out = [{"n": i, "id": x["id"], "question": x["question"],
                "criteres": ((x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""))[:1800],
                "contexte": (x.get("background") or "")[:600]} for i, x in enumerate(E[champ], 1)]
        (dossier / f"reprise-{champ}.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{champ} : {len(out)} questions")
    return 0


def noter(paires: list[tuple], juste) -> dict:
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
    E = json.loads(ECH.read_text(encoding="utf-8"))
    C = json.loads(CTRL.read_text(encoding="utf-8"))
    res = {}
    cs = {c["id"]: c for c in C["seuil"]}
    assert set(cs) >= {x["id"] for x in E["seuil"]}, "contrôleur incomplet (seuil)"
    lus = {x["id"]: lr.lire_seuil(visible(x)) for x in E["seuil"]}
    for champ in ("seuil", "sens", "unite"):
        res[champ] = noter([(lus[i].get(champ), cs[i].get(champ)) for i in lus],
                           lambda a, b, c=champ: juste_seuil(c, a, b))
    cd = {c["id"]: c.get("echeance") for c in C["date_limite"]}
    assert set(cd) >= {x["id"] for x in E["date_limite"]}, "contrôleur incomplet (date limite)"
    res["date_limite"] = noter([(lr.date_limite(visible(x)), cd[x["id"]]) for x in E["date_limite"]],
                               lambda a, b: abs((date.fromisoformat(a) - date.fromisoformat(b)).days) <= 1)
    sortie = {"champs": res, "meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                      "n_seuil": len(E["seuil"]), "n_date": len(E["date_limite"])}}
    SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sortie, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "aveugle":
        raise SystemExit(aveugle(Path(sys.argv[2])))
    raise SystemExit(test())
