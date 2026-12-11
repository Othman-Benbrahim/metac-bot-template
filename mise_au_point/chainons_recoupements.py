"""Recoupements des chaînons environnement-humain (demande de l'auteur, 2026-12-11).

Lit ecosystemes/chainons/*.yaml, vérifie que chaque compartiment cité existe dans la carte (ecosystemes/*.yaml), puis
compte : compartiments où tombent le plus de mécanismes, maillons humains les plus traversés, et points de convergence
(compartiments atteints par plusieurs familles d'environnement différentes). Écrit registre/chainons-recoupements.json.
Aucun calcul sur des données : c'est un comptage de la structure relevée.

    uv run python mise_au_point/chainons_recoupements.py
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))


def compartiments_carte() -> set[str]:
    out = set()
    for f in sorted((RACINE / "ecosystemes").glob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if isinstance(d, dict):
            for c in d.get("compartiments") or []:
                if isinstance(c, dict) and c.get("id"):
                    out.add(f"{f.stem}:{c['id']}")
    return out


def mecanismes() -> list[dict]:
    """Mécanismes du relevé transversal, plus les chaînons de l'écosystème économie mis au même format."""
    out = []
    t = yaml.safe_load((RACINE / "ecosystemes/chainons/transversal.yaml").read_text(encoding="utf-8"))
    for m in t["mecanismes"]:
        out.append({"id": m["id"], "environnement": m["environnement"], "humain": m.get("humain") or [],
                    "tombe_sur": m.get("tombe_sur") or [], "statut": m["statut"]})
    e = yaml.safe_load((RACINE / "ecosystemes/chainons/economie-entreprises.yaml").read_text(encoding="utf-8"))
    for i, r in enumerate(e["relations"]):
        out.append({"id": f"eco_{i}_{r['de']}_{r['vers']}", "environnement": ", ".join(r.get("environnement") or []),
                    "humain": [], "tombe_sur": [f"economie-entreprises:{r['vers']}"], "statut": r["statut"]})
    return out


FAMILLES = {  # famille d'environnement d'après les mots du champ « environnement »
    "chaleur_meteo": ("chaleur", "pluie", "météo", "temps", "canicule", "sécheresse", "hiver", "el niño", "ciel", "soleil", "température", "anomalies"),
    "lumiere_rythme": ("jour", "heure", "pause", "sommet", "nocturne", "vieillissement", "saison"),
    "pollution": ("pollution", "plomb", "particules"),
    "catastrophe_menace": ("catastrophe", "attentat", "épidémie", "menace", "crise", "rumeur", "accident"),
    "calendrier_rituel": ("ramadan", "fête", "vacances", "anniversaire", "pèlerinage", "rassemblements religieux"),
    "sport_spectacle": ("défaite", "victoire", "équipe", "qualification"),
    "milieu_mediatique": ("chaîne", "radio", "facebook", "presse", "actualité", "plateforme", "internet", "médiatique", "titres", "récit", "messages"),
    "rarete_prix": ("prix", "manque", "fermeture", "jeunes hommes", "engrais"),
    "milieu_bati_relief": ("montagne", "forêt", "ville", "quartier", "densit", "relief"),
    "pouvoir_groupe": ("régime", "cercle", "chef", "dirigeant", "humiliation", "contact", "histoire", "décisions des autres", "camp politique", "nombre de gens", "experts", "premier chiffre", "grands projets", "amis"),
    "ciel_espace": ("éclipse", "comète", "tempête solaire"),
}


def famille(env: str) -> str:
    e = env.lower()
    for f, mots in FAMILLES.items():
        if any(m in e for m in mots):
            return f
    return "autre"


def calculer() -> dict:
    carte = compartiments_carte()
    M = mecanismes()
    inconnus = sorted({c for m in M for c in m["tombe_sur"] + m["humain"] if ":" in c and c not in carte})
    par_comp = collections.defaultdict(list)
    for m in M:
        for c in m["tombe_sur"]:
            par_comp[c].append(m)
    par_maillon = collections.Counter(h for m in M for h in m["humain"])
    convergences = []
    for c, ms in par_comp.items():
        fams = sorted({famille(m["environnement"]) for m in ms})
        if len(fams) >= 3:
            convergences.append({"compartiment": c, "mecanismes": len(ms), "familles": fams,
                                 "ids": sorted(m["id"] for m in ms)})
    convergences.sort(key=lambda x: (-len(x["familles"]), -x["mecanismes"]))
    ecos = collections.Counter(c.split(":")[0] for m in M for c in m["tombe_sur"])
    return {
        "mecanismes": len(M),
        "statuts": dict(collections.Counter(m["statut"] for m in M)),
        "familles": dict(collections.Counter(famille(m["environnement"]) for m in M)),
        "compartiments_atteints": len(par_comp),
        "ecosystemes_atteints": len(ecos),
        "ecosystemes_de_la_carte": len({c.split(":")[0] for c in carte}),
        "compartiments_inconnus": inconnus,
        "plus_atteints": [{"compartiment": c, "mecanismes": len(ms)} for c, ms in
                          sorted(par_comp.items(), key=lambda x: -len(x[1]))[:15]],
        "maillons_humains": [{"maillon": h, "mecanismes": n} for h, n in par_maillon.most_common(15)],
        "convergences": convergences,
    }


if __name__ == "__main__":
    R = calculer()
    (RACINE / "registre/chainons-recoupements.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in R.items() if k not in ("convergences",)}, ensure_ascii=False, indent=1))
    for c in R["convergences"]:
        print(c["compartiment"], c["mecanismes"], c["familles"])
