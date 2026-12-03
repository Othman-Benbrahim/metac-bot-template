"""Adaptateurs des sources collectées mais absentes de la carte, lot C (2026-12-03, décision de l'auteur : « toutes les
informations utiles branchées sur la carte des écosystèmes »).
Mêmes conventions que les lots A et B : chaque fonction (reg, *paramètres) rend une série triée [(AAAA-MM-JJ, valeur)]
lue dans registre/, sans réseau. Comptes agrégés seulement : aucune partie aux procès, aucun nom de personne.

  cyber_kev[:rancongiciel]       failles exploitées ajoutées au catalogue KEV de la CISA, par jour (collecte_cyber.py)
  cyber_nvd[:critiques]          failles publiées au NVD par mois, toutes ou critiques seulement (collecte_cyber.py)
  rougeole                       cas de rougeole cumulés de l'année aux États-Unis, relevé hebdomadaire du CDC (collecte_fred.py)
  era5:<point>[:<colonne>]       réanalyse ERA5-Land d'un bassin agricole (collecte_agro.py) : tmax (défaut) ou pluie_mm
                                 (sol_0_7 et sol_7_28 sont vides au registre au 2026-12-03) ; points : beauce, iowa, pampa…

Non branché : IFES ElectionGuide (élections à venir) n'est qu'une liste du moment, sans historique ; un compte à rebours
tiré de cette liste inventerait le passé. La carte garde le compte à rebours Wikidata (adaptateur « elections »).
  proces[:<famille>]             procès contre l'administration américaine déposés par mois, tracker de Just Security
                                 (collecte_justsecurity.py) ; famille : bloque, bloque_temp, attente, clos…
"""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

import adaptateurs as ad
import adaptateurs_sources_a as sa

TOUS = "tous"


def _lignes(reg: Path, nom: str) -> list[dict]:
    """CSV du registre ; les lignes de commentaire « # … » en tête sont sautées ; absent → []."""
    f = reg / nom
    if not f.exists():
        return []
    with f.open(encoding="utf-8", newline="") as fo:
        return list(csv.DictReader(l for l in fo if not l.startswith("#")))


def cyber_kev(reg: Path, filtre: str = TOUS) -> list[tuple[str, float]]:
    """Failles ajoutées au catalogue KEV (exploitées dans la nature) par jour ; « rancongiciel » : seulement celles
    dont la CISA note l'usage connu par des rançongiciels. Série du premier ajout à aujourd'hui (0 les jours sans ajout)."""
    c = Counter(sa._jour(r.get("date_ajout")) for r in _lignes(reg, "cyber-kev.csv")
                if filtre == TOUS or (filtre == "rancongiciel" and (r.get("rancongiciel") or "").lower() == "oui"))
    c.pop(None, None)
    if not c:
        return []
    return sa._quotidien(c, min(c), datetime.utcnow().date().isoformat())


def cyber_nvd(reg: Path, colonne: str = "publiees") -> list[tuple[str, float]]:
    """Failles publiées au NVD par mois (le 1er du mois porte le compte du mois) ; colonne « publiees » ou « critiques ».
    Le mois en cours, incomplet, est omis."""
    mois_courant = datetime.utcnow().strftime("%Y-%m")
    return sorted((r["mois"] + "-01", float(r[colonne] or 0)) for r in _lignes(reg, "cyber-nvd-mois.csv")
                  if r.get("mois") and r["mois"] < mois_courant and (r.get(colonne) or "").strip())


def rougeole(reg: Path) -> list[tuple[str, float]]:
    """Cas de rougeole cumulés depuis le 1er janvier aux États-Unis (CDC), un point par relevé hebdomadaire."""
    return sorted((r["jour"], float(r["total"])) for r in _lignes(reg, "rougeole-cdc.csv")
                  if sa._jour(r.get("jour")) and (r.get("total") or "").strip())


def era5(reg: Path, point: str, colonne: str = "tmax") -> list[tuple[str, float]]:
    """Série quotidienne ERA5-Land d'un bassin agricole : tmax (°C), sol_0_7 et sol_7_28 (humidité du sol, m³/m³),
    pluie_mm. Les jours sans valeur pour cette colonne sont omis."""
    return sorted((r["jour"], float(r[colonne])) for r in _lignes(reg, "era5land-points.csv")
                  if r.get("point") == point and (r.get(colonne) or "").strip())


def proces(reg: Path, famille: str = TOUS) -> list[tuple[str, float]]:
    """Procès contre l'administration américaine déposés par mois (tracker de Just Security) ; famille : statut regroupé
    (bloque, bloque_temp, attente, clos…) ou tous. Le mois en cours, incomplet, est omis."""
    mois_courant = datetime.utcnow().strftime("%Y-%m")
    c = Counter((sa._jour(r.get("depot")) or "")[:7] for r in _lignes(reg, "justsecurity/proces.csv")
                if famille == TOUS or r.get("famille") == famille)
    c.pop("", None)
    if not c:
        return []
    out, m = [], min(c)
    while m < mois_courant:
        out.append((m + "-01", float(c.get(m, 0))))
        a, mm = int(m[:4]), int(m[5:7]) + 1
        m = f"{a + (mm > 12)}-{(mm - 1) % 12 + 1:02d}"
    return out


def flotte_fantome(reg: Path, filtre: str = TOUS) -> list[tuple[str, float]]:
    """Actions d'États occidentaux contre des navires de la flotte fantôme russe (arraisonnements, détentions, saisies,
    procès…), par mois ; jeu d'I. Bischoff (Discuss Data, Zenodo 21068580, ODC-By), collecte_zenodo.py.
    filtre : « saisis » (navire encore saisi), « sanctionnes » (navire sanctionné par l'UE) ou tous. Les mois sont
    continus jusqu'au mois de la dernière mise à jour du jeu (pas au-delà : un mois non couvert n'est pas un zéro)."""
    fichiers = sorted((reg / "zenodo" / "21068580").glob("*.csv"))
    if not fichiers:
        return []
    with fichiers[0].open(encoding="utf-8", newline="") as fo:
        lignes = list(csv.reader(fo))
    maj = next((l[0] for l in lignes[:3] if l and "updated" in l[0].lower()), "")
    entete = next((i for i, l in enumerate(lignes) if l and l[0].strip().lower().startswith("no")), None)
    if entete is None:
        return []
    noms = [x.strip().lower() for x in lignes[entete]]
    ix = {k: noms.index(k) for k in ("date", "result", "sanctioned by eu") if k in noms}
    c = Counter()
    for l in lignes[entete + 1:]:
        if len(l) <= ix.get("date", 99):
            continue
        j = l[ix["date"]].strip()                           # « 14.06.2026 »
        if len(j) != 10 or j[2] != ".":
            continue
        if filtre == "saisis" and "seized" not in (l[ix["result"]] if "result" in ix else "").lower():
            continue
        if filtre == "sanctionnes" and (l[ix["sanctioned by eu"]] if "sanctioned by eu" in ix else "").strip().lower() != "yes":
            continue
        c[f"{j[6:10]}-{j[3:5]}"] += 1
    if not c:
        return []
    import re as _re
    m_maj = _re.search(r"(\d{2})\.(\d{2})\.(\d{4})", maj)
    fin = f"{m_maj.group(3)}-{m_maj.group(2)}" if m_maj else max(c)
    out, m = [], min(c)
    while m <= fin:
        out.append((m + "-01", float(c.get(m, 0))))
        a, mm = int(m[:4]), int(m[5:7]) + 1
        m = f"{a + (mm > 12)}-{(mm - 1) % 12 + 1:02d}"
    return out


MIN_TESTS_OONI_AC = 50     # en dessous, la part mensuelle repose sur trop peu de mesures


def ooni_asie_centrale(reg: Path, pays: str) -> list[tuple[str, float]]:
    """Part mensuelle (en %) des domaines testés jugés bloqués (confirmés ou probables) dans un pays d'Asie centrale
    (KZ, KG, TJ, TM, UZ), calculée par les auteurs de l'étude de l'Université d'État de Termez à partir des mesures
    OONI (Zenodo 24097295, données CC BY-NC-SA 4.0), collecte_zenodo.py. Mois de moins de MIN_TESTS_OONI_AC domaines
    testés omis. Sert aussi de contrôle croisé de notre série « ooni »."""
    out = []
    for r in _lignes(reg, "zenodo/24097295/blocking_country_month.csv"):
        try:
            if r.get("country") == pays.upper() and int(r.get("tested") or 0) >= MIN_TESTS_OONI_AC:
                out.append((r["month"] + "-01", round(100 * float(r["blocked_share"]), 3)))
        except (KeyError, ValueError):
            continue
    return sorted(out)


ad.ADAPTATEURS.update({
    "flotte_fantome": flotte_fantome, "ooni_asie_centrale": ooni_asie_centrale, "cyber_kev": cyber_kev, "cyber_nvd": cyber_nvd, "rougeole": rougeole, "era5": era5,
    "proces": proces,
})
