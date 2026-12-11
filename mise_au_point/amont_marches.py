"""Exploration descriptive (demande de l'auteur, 2026-12-11, 0 h 51 et 1 h 43) : quels mécanismes de la carte des
écosystèmes remontent vers les prix de marché, et lesquels pourraient bouger AVANT eux ?

On part des compartiments de la carte qui portent un prix suivi par la brique des seuils (traces fred:SP500, NASDAQCOM,
DJIA, CBBTCUSD, CBETHUSD, DCOILBRENTEU, DCOILWTICO) ou dont le nom désigne un marché financier, puis on remonte le
graphe (relations des fiches et ponts « cause » ; les ponts « même chose » relient deux lectures d'un même phénomène ;
les ponts « voisinage » ne transmettent rien) jusqu'à 3 maillons. Pour chaque compartiment en amont : distance, délais
des maillons, nombre de chemins distincts vers les marchés (recoupement), séries que nous collectons déjà, et une
étiquette « niche » quand la série ne vient pas des grandes statistiques publiques.

Aucun calcul de prévision, aucun réglage : c'est un inventaire, qui sert à choisir quoi préenregistrer.
Sortie : registre/amont-marches.json.

    uv run python mise_au_point/amont_marches.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
import ecosystemes as eco  # noqa: E402

SORTIE = RACINE / "registre" / "amont-marches.json"
PRIX = {"SP500": "actions", "NASDAQCOM": "actions", "DJIA": "actions", "CBBTCUSD": "crypto", "CBETHUSD": "crypto",
        "DCOILBRENTEU": "petrole", "DCOILWTICO": "petrole"}
NOM_MARCHE = re.compile(r"^(marchés? financiers?|marchés? actions?|indices? boursiers?|cryptomonnaies?)\b", re.I)
# séries « grand public » : tout le monde les lit le même jour ; le reste est étiqueté niche
GRAND_PUBLIC = {"fred", "bls", "eurostat", "wdi", "owid", "bis_taux", "imf", "oecd", "dbnomics", "estat", ""}
VITE = {"heures", "jours", "heures à jours", "jours à semaines", "semaines", "semaines à mois"}
PROFONDEUR = 3


def cibles(g: dict) -> dict[str, set[str]]:
    out = defaultdict(set)
    for n in g["noeuds"]:
        for t in n["traces"]:
            s = (t.get("adaptateur") or "").split(":")[-1]
            if s in PRIX:
                out[n["id"]].add(PRIX[s])
        if NOM_MARCHE.search(n.get("nom") or ""):
            out[n["id"]].add("marche (nom)")
    return out


def aretes_entrantes(g: dict) -> dict[str, list[dict]]:
    """vers → [{de, delai, effet, sorte, texte}] ; les ponts « même chose » vont dans les deux sens, sans délai."""
    ent = defaultdict(list)
    for r in g["relations"]:
        ent[r["vers"]].append({"de": r["de"], "delai": r.get("delai"), "effet": r.get("effet"), "sorte": "relation",
                               "texte": (r.get("texte") or "")[:140]})
    for p in g["ponts"]:
        if not p.get("resolu") or p.get("type") == "voisinage":
            continue
        ent[p["vers"]].append({"de": p["de"], "delai": None, "effet": None, "sorte": f"pont {p.get('type')}",
                               "texte": (p.get("nature") or "")[:140]})
        if p.get("type") == "meme":
            ent[p["de"]].append({"de": p["vers"], "delai": None, "effet": None, "sorte": "pont meme",
                                 "texte": (p.get("nature") or "")[:140]})
    return ent


def remonter(g: dict) -> dict:
    noeuds = {n["id"]: n for n in g["noeuds"]}
    cib = cibles(g)
    ent = aretes_entrantes(g)
    amont: dict[str, dict] = {}
    for c, familles in cib.items():
        file = deque([(c, 0, [])])
        vus = {c}
        while file:
            x, d, chemin = file.popleft()
            if d == PROFONDEUR:
                continue
            for a in ent.get(x, []):
                y = a["de"]
                if y in vus or y not in noeuds:
                    continue
                vus.add(y)
                ch = [{"de": y, "vers": x, "delai": a["delai"], "effet": a["effet"], "sorte": a["sorte"], "texte": a["texte"]}] + chemin
                e = amont.setdefault(y, {"distance": d + 1, "cibles": set(), "familles": set(), "chemins": []})
                e["distance"] = min(e["distance"], d + 1)
                e["cibles"].add(c)
                e["familles"] |= familles
                if len(e["chemins"]) < 3:
                    e["chemins"].append(ch)
                file.append((y, d + 1, ch))
    lignes = []
    for y, e in amont.items():
        if y in cib:
            continue
        n = noeuds[y]
        traces = [t for t in n["traces"] if t.get("statut") == "collecte" and t.get("adaptateur")]
        sources = sorted({t["adaptateur"].split(":")[0] for t in traces})
        niche = [s for s in sources if s not in GRAND_PUBLIC]
        premier = e["chemins"][0][0]["delai"] if e["chemins"] else None
        rapide = any(ch[0]["delai"] in VITE for ch in e["chemins"])
        # rang descriptif, pas une probabilité : série collectée, niche, recoupement, proximité, rapidité
        rang = (2 if traces else 0) + (1 if niche else 0) + min(len(e["cibles"]), 4) * 0.5 + (PROFONDEUR + 1 - e["distance"]) * 0.5 + (1 if rapide else 0)
        lignes.append({"compartiment": y, "nom": n.get("nom"), "distance": e["distance"], "familles": sorted(e["familles"]),
                       "recoupement": len(e["cibles"]), "series_collectees": [t["adaptateur"] for t in traces],
                       "niche": niche, "premier_delai": premier, "rapide": rapide, "rang": round(rang, 2),
                       "chemins": [[f"{m['de']} → {m['vers']} ({m['sorte']}, {m['delai'] or '?'})" for m in ch] for ch in e["chemins"]]})
    lignes.sort(key=lambda r: (-r["rang"], r["distance"], r["compartiment"]))
    return {"cibles": {c: sorted(f) for c, f in cib.items()}, "amont": lignes,
            "bilan": {"cibles": len(cib), "compartiments_en_amont": len(lignes),
                      "avec_serie_collectee": sum(bool(r["series_collectees"]) for r in lignes),
                      "avec_serie_niche": sum(bool(r["niche"]) for r in lignes),
                      "rapides": sum(r["rapide"] for r in lignes)}}


def principal() -> dict:
    g = eco.assembler(eco.charger())
    r = remonter(g)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


if __name__ == "__main__":
    r = principal()
    print(json.dumps(r["bilan"], ensure_ascii=False))
    print("cibles :", ", ".join(f"{c} ({'/'.join(f)})" for c, f in r["cibles"].items()))
    for x in r["amont"][:40]:
        print(f"{x['rang']:>4} d{x['distance']} ×{x['recoupement']} {x['compartiment']:<48} {','.join(x['familles']):<22} "
              f"{x['premier_delai'] or '?':<12} niche={','.join(x['niche']) or '-'} séries={len(x['series_collectees'])}")
