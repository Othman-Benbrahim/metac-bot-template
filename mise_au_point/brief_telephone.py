"""Brief sur le téléphone : préparation de l'échantillon (préenregistrement preenregistrements/brief-telephone.md).

Tire 20 articles (graine 20261209) parmi les briefs « ok » des deux dernières nuits dont la page a été lue, et écrit
registre/brief-telephone-echantillon.json : adresse, titre, média, compartiments permis (avec leurs noms) et brief
contrôlé du serveur comme référence. Aucun texte d'article : le téléphone relit la page lui-même, en mémoire.

    uv run python mise_au_point/brief_telephone.py preparer
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

JOURNAL = ICI / "briefs" / "journal.jsonl"
SORTIE = ICI / "registre" / "brief-telephone-echantillon.json"
GRAINE, TAILLE = 20261209, 20


def lignes_eligibles(lignes: list[dict]) -> list[dict]:
    ok = [l for l in lignes if l.get("statut") == "ok" and l.get("page_lue") and l.get("jour") and l.get("brief")]
    jours = sorted({l["jour"] for l in ok})[-2:]
    vus, out = set(), []
    for l in ok:
        if l["jour"] in jours and l["url"] not in vus:
            vus.add(l["url"])
            out.append(l)
    return sorted(out, key=lambda l: l["url"])


def tirer(lignes: list[dict]) -> list[dict]:
    el = lignes_eligibles(lignes)
    return random.Random(GRAINE).sample(el, min(TAILLE, len(el)))


def preparer() -> int:
    import brief
    lignes = [json.loads(x) for x in JOURNAL.read_text(encoding="utf-8").splitlines() if x.strip()]
    noms = brief.noms_compartiments()
    cas = []
    for l in tirer(lignes):
        permis = brief.candidats(l.get("titre_source", ""))
        for c in l["brief"].get("compartiments", []):
            if c not in permis:
                permis.append(c)
        cas.append({"url": l["url"], "media": l["media"], "titre": l.get("titre_source", ""), "jour": l["jour"],
                    "permis": [[c, noms.get(c, "")] for c in permis[:25]],
                    "reference": {"modele": l.get("modele"), "brief": l["brief"]}})
    SORTIE.write_text(json.dumps({"preenregistrement": "preenregistrements/brief-telephone.md", "graine": GRAINE,
                                  "jours": sorted({c["jour"] for c in cas}), "cas": cas},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cas)} articles tirés ({', '.join(sorted({c['jour'] for c in cas}))}) → {SORTIE.relative_to(ICI)}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["preparer"]:
        sys.exit(preparer())
    print(__doc__)
    sys.exit(1)
