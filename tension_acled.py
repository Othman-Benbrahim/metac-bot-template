"""Tension qui monte (ACLED) : une note en 4 crans par pays, seule chose publiée des données ACLED, 2026-12-13.

Accord de l'auteur (13/12, 21 h 59 « poster l'interprétation sans les données, en donnant une échelle » ; 22 h 01 « oui »).
La licence ACLED interdit de republier les données mais autorise une production transformée, qu'on ne peut pas
retourner pour retrouver les chiffres, non commerciale et citée (https://acleddata.com/eula, section 3.1 ;
https://acleddata.com/attributionpolicy). D'où :
  - le calcul se fait sur le serveur, à partir des fichiers ACLED de ~/donnees/acled (qui n'en sortent jamais) ;
  - on publie seulement un cran par pays (0 à 3), qui mesure le CHANGEMENT du pays par rapport à son propre passé,
    jamais un nombre d'événements, une date d'événement ou un lieu ;
  - le fichier publié porte la citation demandée par ACLED : date d'accès, filtres, transformation.

Cran : r = (événements de violence politique des 4 semaines récentes + 1)
           / (moyenne des fenêtres de 4 semaines des 52 semaines d'avant + 1)
  0 « stable ou en baisse » (r < 1,25, ou moins de 10 événements sur les 4 semaines, ou moins de 5 de plus que la
    moyenne : premier passage du 13/12, de petits nombres donnaient de fausses « fortes hausses »)
  1 « hausse légère » (1,25 ≤ r < 1,75)   2 « hausse marquée » (1,75 ≤ r < 2,5)   3 « forte hausse » (r ≥ 2,5)
Relecture indépendante du 13/12, appliquée :
  - la semaine la plus récente est laissée de côté (ACLED complète ses dernières semaines après coup) ;
  - semaines comptées sur le calendrier (pas de 7 jours depuis la fin), pas sur les semaines présentes ;
  - fin calculée région par région : un pays dont le fichier régional est en retard n'a pas de cran (gris), au lieu
    d'un faux « stable » ; idem un pays dont la région ne couvre pas toute la fenêtre ;
  - date d'accès = dernier téléchargement réussi (resume.json sans refus), sinon le fichier ACLED le plus récent.
    python tension_acled.py      # écrit registre/acled-tension.json
"""
from __future__ import annotations

import csv
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DOSSIER = Path.home() / "donnees" / "acled"
SORTIE = Path("registre") / "acled-tension.json"
SEMAINES_RECENTES, SEMAINES_PASSE, MIN_EVENEMENTS, SEMAINES_ECARTEES = 4, 52, 10, 1
HAUSSE_MIN = 5   # 2026-12-13, premier passage : sans hausse absolue, un pays presque calme passait en « forte hausse »
                 # pour quelques événements (Oman, Moldavie…) ; il faut au moins 10 événements et 5 de plus qu'à l'habitude
SEUILS = (1.25, 1.75, 2.5)
CRANS = ("stable ou en baisse", "hausse légère", "hausse marquée", "forte hausse")
MOIS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December")


def cran(recent: list[float], passe: list[float]) -> int | None:
    """Cran d'un pays : `recent` = les 4 semaines récentes, `passe` = les 52 d'avant (dans l'ordre)."""
    if len(recent) < SEMAINES_RECENTES or len(passe) < SEMAINES_PASSE:
        return None
    n = sum(recent)
    if n < MIN_EVENEMENTS:
        return 0
    fenetres = [sum(passe[i:i + SEMAINES_RECENTES]) for i in range(0, len(passe) - SEMAINES_RECENTES + 1)]
    m = sum(fenetres) / len(fenetres)
    if n - m < HAUSSE_MIN:
        return 0
    r = (n + 1) / (m + 1)
    return sum(r >= s for s in SEUILS)


def crans(chemin: Path) -> tuple[dict[str, int], str | None, dict]:
    """{pays (nom ACLED) : cran}, la dernière semaine utilisée, et un bilan (régions en retard, lignes rejetées)."""
    par: dict[str, dict[str, float]] = {}
    region_de: dict[str, str] = {}
    rejet = 0
    with chemin.open(encoding="utf-8") as h:
        for r in csv.DictReader(h):
            try:
                v = float(r["violence"] or 0)
                if not math.isfinite(v):
                    raise ValueError
                par.setdefault(r["pays"], {})[r["semaine"]] = v
                region_de[r["pays"]] = r.get("region") or ""
            except (KeyError, ValueError, TypeError):
                rejet += 1
    bilan = {"lignes_rejetees": rejet, "regions_en_retard": [], "sans_region": False}
    if not par:
        return {}, None, bilan
    if not any(region_de.values()):
        bilan["sans_region"] = True                # anciennes séries : on ne sait pas repérer un fichier en retard
        return {}, None, bilan
    # semaines de chaque région
    debut_r: dict[str, str] = {}
    fin_r: dict[str, str] = {}
    for p, d in par.items():
        g = region_de[p]
        debut_r[g] = min(debut_r.get(g, "9999"), min(d))
        fin_r[g] = max(fin_r.get(g, ""), max(d))
    # jour de semaine le plus courant (ACLED : samedi partout) ; une région datée d'un autre jour est écartée, sinon
    # aucune de ses semaines ne correspondrait (faux « stable »), et la fin se lit sur les régions bien datées
    from collections import Counter
    jour = Counter(date.fromisoformat(x).weekday() for d in par.values() for x in d).most_common(1)[0][0]
    decalees = {region_de[p] for p, d in par.items() if any(date.fromisoformat(x).weekday() != jour for x in d)}
    fin_globale = max((f for g, f in fin_r.items() if g not in decalees), default=None)
    if fin_globale is None:
        bilan["regions_decalees"] = sorted(decalees)
        return {}, None, bilan
    bilan["regions_en_retard"] = sorted(g for g, f in fin_r.items() if f < fin_globale and g not in decalees)
    bilan["regions_decalees"] = sorted(decalees)
    if 2 * len(set(bilan["regions_en_retard"]) | decalees) > len(fin_r):
        bilan["trop_de_regions_ecartees"] = True     # téléchargement partiel : on garde l'ancien fichier publié
        return {}, None, bilan
    derniere = date.fromisoformat(fin_globale) - timedelta(weeks=SEMAINES_ECARTEES)
    total = SEMAINES_RECENTES + SEMAINES_PASSE
    fen = [(derniere - timedelta(weeks=total - 1 - k)).isoformat() for k in range(total)]
    out = {}
    for p, d in par.items():
        g = region_de[p]
        if g in decalees or fin_r[g] < fin_globale or debut_r[g] > fen[0]:
            continue                                # région en retard ou trop récente : pas de cran (gris)
        v = [d.get(s, 0.0) for s in fen]           # une semaine absente d'une région à jour = aucun événement
        c = cran(v[SEMAINES_PASSE:], v[:SEMAINES_PASSE])
        if c is not None:
            out[p] = c
    return dict(sorted(out.items())), fen[-1], bilan


def date_acces(dossier: Path = DOSSIER) -> str | None:
    """Jour du dernier téléchargement réussi (resume.json sans refus), sinon du fichier ACLED le plus récent."""
    try:
        r = json.loads((dossier / "resume.json").read_text(encoding="utf-8"))
        if not r.get("refus") and r.get("date"):
            return r["date"][:10]
    except (OSError, ValueError):
        pass
    fs = list(dossier.glob("*aggregated_data*.xlsx"))
    if not fs:
        return None
    return datetime.fromtimestamp(max(f.stat().st_mtime for f in fs), timezone.utc).date().isoformat()


def citation(jour: str) -> str:
    d = date.fromisoformat(jour)
    return f"ACLED, accessed on {d.day} {MOIS_EN[d.month - 1]} {d.year}. www.acleddata.com"


def principal() -> int:
    import collecte_acled
    if not list(DOSSIER.glob("*aggregated_data*.xlsx")):
        print(f"pas de fichiers ACLED dans {DOSSIER} : rien écrit")
        return 1
    collecte_acled.series(DOSSIER)                 # séries recalculées (colonne région) à partir des fichiers gardés
    c, fin, bilan = crans(DOSSIER / "series.csv")
    print(f"bilan : {bilan}")
    acces = date_acces()
    if not c or not acces:
        print("aucun cran calculable : rien écrit (l'ancien fichier publié reste, avec sa semaine de fin)")
        return 1
    doc = {
        "titre": "Tension qui monte (ACLED)",
        "citation": citation(acces),
        "acces": acces,
        "semaine_fin": fin,
        "filtres": "tous pays des fichiers agrégés ACLED (région × semaine × province), événements de violence "
                   "politique (disorder type « political violence »), sans les manifestations",
        "transformation": "par pays : événements de 4 semaines (la plus récente écartée, encore incomplète) rapportés à "
                          "la moyenne des fenêtres de 4 semaines des 52 semaines d'avant, réduits à 4 crans ; aucun "
                          "chiffre publié ; pays d'une région en retard laissés sans cran",
        "crans": list(CRANS),
        "pays": c,
    }
    SORTIE.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    compte = [sum(1 for v in c.values() if v == k) for k in range(4)]
    print(f"{len(c)} pays ; par cran : {dict(zip(CRANS, compte))} ; semaine de fin {fin}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
