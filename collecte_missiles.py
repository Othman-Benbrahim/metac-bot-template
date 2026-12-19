"""Missiles et drones lancés contre l'Ukraine, par jour (2026-12-19, « Branche ce que tu peux » ; clés Kaggle mises par
l'auteur). Source : jeu Kaggle « Massive Missile Attacks on Ukraine » (Petro Ivaniuk, piterfm), tiré des bilans de
l'armée de l'air ukrainienne, licence CC BY-NC-SA 4.0 (attribution, usage non commercial, partage à l'identique).
Nous ne gardons que des totaux par jour et par famille (drones, missiles, total), sous la même licence.

Jour = date de fin de la période d'attaque (le bilan du matin couvre la nuit). Familles : drones (drones d'attaque et
leurres), missiles, reconnaissance (drones de reconnaissance, à part), total (tout), bilan_national (lignes « Ukraine »
du bilan du matin, le chiffre cité par les dépêches ; les lignes régionales des commandements peuvent le recouper,
contrôle sur le vrai fichier du 19/12 : doute non levé). Une ligne qui mêle des familles
(« Kalibr and Shahed-136/131 ») ne compte que dans le total. Pas de regard vers l'avant : `vu_le` est le jour où la
ligne a été vue pour la première fois avec ces valeurs ; une valeur révisée plus tard prend la date de sa révision.
Lignes de la première collecte (historique) : vu_le = jour + 1 (le jeu Kaggle suit le bilan avec retard), et ces
valeurs historiques peuvent contenir des corrections faites après coup.

    uv run python collecte_missiles.py      # (KAGGLE_API_TOKEN, ou KAGGLE_USERNAME et KAGGLE_KEY)
"""
from __future__ import annotations

import csv
import io
import re
import os
import zipfile
from datetime import date, timedelta
from pathlib import Path

SORTIE = Path("registre") / "missiles-ukraine.csv"
JEU = "piterfm/massive-missile-attacks-on-ukraine"
URL = f"https://www.kaggle.com/api/v1/datasets/download/{JEU}"
CHAMPS = ["jour", "famille", "lances", "abattus", "vu_le"]
DRONES = ("uav", "drone", "shahed", "geran", "gerbera", "lancet", "orlan", "supercam", "zala", "merlin", "harpia")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


RECONNAISSANCE = ("reconnaissance", "orlan", "supercam", "zala", "merlin", "forpost", "eleron", "granat")


def _famille_de(modele: str, categorie: str = "", type_: str = "") -> str:
    texte = f"{modele} {categorie} {type_}".lower()
    if any(r in texte for r in RECONNAISSANCE):
        return "reconnaissance"
    if "uav" in texte or any(d in texte for d in DRONES):
        return "drones"
    return "missiles"


def familles_modeles(lignes: list[dict]) -> dict[str, str]:
    """Modèle → « drones », « reconnaissance » ou « missiles » d'après missiles_and_uavs.csv."""
    return {str(x.get("model") or "").strip(): _famille_de(str(x.get("model") or ""), str(x.get("category") or ""),
                                                           str(x.get("type") or ""))
            for x in lignes if x.get("model")}


def famille(modele: str, table: dict[str, str]) -> str:
    """Famille d'une ligne ; « mixte » si les modèles listés (« A and B ») sont de familles différentes."""
    m = (modele or "").strip()
    if m in table:
        return table[m]
    parts = [p.strip() for p in m.split(" and ") if p.strip()]
    # modèle inconnu écrit en cyrillique, ou bombe : famille incertaine, compté dans le total seulement
    if any(p not in table and (re.search(r"[\u0400-\u04ff]", p) or "bomb" in p.lower()) for p in parts):
        return "mixte"
    fams = {table.get(p) or _famille_de(p) for p in parts}
    return fams.pop() if len(fams) == 1 else "mixte"


def totaux(attaques: list[dict], table: dict[str, str]) -> dict[tuple[str, str], tuple[float, float]]:
    t: dict[tuple[str, str], list[float]] = {}
    for x in attaques:
        j = str(x.get("time_end") or x.get("time_start") or "")[:10]
        if len(j) != 10:
            continue
        f = famille(str(x.get("model") or ""), table)
        cles = [(j, "total")] + ([(j, f)] if f != "mixte" else [])
        # bilan national : les lignes « Ukraine » du bilan du matin (le chiffre que citent les dépêches) ; les lignes
        # régionales (commandements Ouest, Sud…) peuvent recouper ce bilan, d'où cette famille à part
        if str(x.get("target") or "").strip().lower() == "ukraine":
            cles.append((j, "bilan_national"))
        for k in cles:
            v = t.setdefault(k, [0.0, 0.0])
            v[0] += _num(x.get("launched"))
            v[1] += _num(x.get("destroyed"))
    return {k: (v[0], v[1]) for k, v in t.items()}


def fusionner(anciens: list[dict], nouveaux: dict, auj: str, premiere: bool) -> list[dict]:
    garde = {(r["jour"], r["famille"]): r for r in anciens}
    for (j, f), (l, a) in nouveaux.items():
        r = garde.get((j, f))
        if r and float(r["lances"]) == l and float(r["abattus"]) == a:
            continue
        lendemain = (date.fromisoformat(j) + timedelta(days=1)).isoformat()
        garde[(j, f)] = {"jour": j, "famille": f, "lances": f"{l:g}", "abattus": f"{a:g}",
                         "vu_le": lendemain if premiere and not r else auj}
    return [garde[k] for k in sorted(garde)]


def telecharger() -> bytes:
    import httpx

    import politesse
    t = os.environ.get("KAGGLE_API_TOKEN", "").strip()
    u, k = os.environ.get("KAGGLE_USERNAME", "").strip(), os.environ.get("KAGGLE_KEY", "").strip()
    with httpx.Client(headers={"User-Agent": politesse.UA, **({"Authorization": f"Bearer {t}"} if t else {})},
                      auth=(u, k) if (u and k and not t) else None, timeout=180, follow_redirects=True) as c:
        if not politesse.autorise(c, URL):
            raise SystemExit("refusé par robots.txt")
        r = c.get(URL)
        r.raise_for_status()
        return r.content


def diagnostic(attaques: list[dict], table: dict[str, str], modeles: list[dict]) -> None:
    """Contrôle sur le vrai fichier (relecture du 19/12) : familles, catégories, nuits à plusieurs lignes."""
    from collections import Counter, defaultdict
    print("catégories :", Counter(str(x.get("category")) for x in modeles).most_common())
    print("familles des modèles :", Counter(table.values()))
    print("modèles vus sans fiche :", Counter(str(x.get("model")) for x in attaques
                                              if str(x.get("model") or "").strip() not in table).most_common(25))
    nuits = defaultdict(list)
    for x in attaques:
        nuits[(x.get("time_start"), x.get("time_end"))].append(x)
    recentes = sorted(nuits, key=lambda k: str(k[1]), reverse=True)[:8]
    for k in recentes:
        print("\nnuit", k)
        for x in nuits[k]:
            print("   ", x.get("model"), "|", x.get("target"), "|", x.get("target_main"), "|", x.get("launched"),
                  x.get("destroyed"), "|", famille(str(x.get("model") or ""), table))


def principal() -> int:
    import sys
    auj = date.today().isoformat()
    z = zipfile.ZipFile(io.BytesIO(telecharger()))
    lire = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode("utf-8", "replace"))))  # noqa: E731
    noms = z.namelist()
    modeles = lire(next(n for n in noms if n.endswith("missiles_and_uavs.csv")))
    table = familles_modeles(modeles)
    attaques = lire(next(n for n in noms if n.endswith("missile_attacks_daily.csv")))
    if "--diagnostic" in sys.argv:
        diagnostic(attaques, table, modeles)
        return 0
    anciens = list(csv.DictReader(SORTIE.open(encoding="utf-8"))) if SORTIE.exists() else []
    lignes = fusionner(anciens, totaux(attaques, table), auj, premiere=not anciens)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS)
        w.writeheader()
        w.writerows(lignes)
    der = max((r["jour"] for r in lignes), default="-")
    print(f"missiles : {len(attaques)} lignes source, {len(lignes)} totaux, dernier jour {der}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
