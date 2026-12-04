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


def _mois_suivant(m: str) -> str:
    a, mm = int(m[:4]), int(m[5:7]) + 1
    return f"{a + (mm > 12)}-{(mm - 1) % 12 + 1:02d}"


def _nom_navire(s: str) -> str:
    import re as _re
    return _re.sub(r"[^a-z0-9]", "", _re.sub(r"\(.*?\)", "", (s or "").lower()))


def _cas_bischoff(reg: Path) -> tuple[list[dict], str | None]:
    """Jeu d'I. Bischoff (Discuss Data, Zenodo 21068580, ODC-By) : actions d'États occidentaux, jusqu'à juin 2026."""
    import re as _re
    fichiers = sorted((reg / "zenodo" / "21068580").glob("*.csv"))
    if not fichiers:
        return [], None
    with fichiers[0].open(encoding="utf-8", newline="") as fo:
        lignes = list(csv.reader(fo))
    maj = next((l[0] for l in lignes[:3] if l and "updated" in l[0].lower()), "")
    m_maj = _re.search(r"(\d{2})\.(\d{2})\.(\d{4})", maj)
    entete = next((i for i, l in enumerate(lignes) if l and l[0].strip().lower().startswith("no")), None)
    if entete is None:
        return [], None
    noms = [x.strip().lower() for x in lignes[entete]]
    ix = {k: noms.index(k) for k in ("date", "name", "result", "sanctioned by eu") if k in noms}
    cas = []
    for l in lignes[entete + 1:]:
        j = l[ix["date"]].strip() if len(l) > ix.get("date", 99) else ""
        if len(j) != 10 or j[2] != ".":
            continue
        cas.append({"mois": f"{j[6:10]}-{j[3:5]}", "navire": _nom_navire(l[ix["name"]] if "name" in ix else ""),
                    "saisi": "seized" in (l[ix["result"]] if "result" in ix else "").lower(),
                    "sanctionne": (l[ix["sanctioned by eu"]] if "sanctioned by eu" in ix else "").strip().lower() == "yes"})
    return cas, (f"{m_maj.group(3)}-{m_maj.group(2)}" if m_maj else None)


def _cas_releve_juridique(reg: Path) -> tuple[list[dict], str | None]:
    """Relevé juridique des arraisonnements et détentions en Europe (Zenodo 24800401, CC BY 4.0), jusqu'au 3 déc. 2026."""
    import re as _re
    fichiers = sorted((reg / "zenodo" / "24800401").glob("*.csv"))
    if not fichiers:
        return [], None
    with fichiers[-1].open(encoding="utf-8", newline="") as fo:
        lignes = list(csv.DictReader(fo))
    cas = []
    for r in lignes:
        j = sa._jour(r.get("Date"))
        if not j:
            continue
        issue = (r.get("Outcome type (coded)") or "").lower()
        cas.append({"mois": j[:7], "navire": _nom_navire(r.get("Vessel")),
                    "saisi": (r.get("Status") or "").strip().lower() == "ongoing" or issue in ("pending", "confiscated"),
                    "sanctionne": (r.get("Sanctions at time of event (coded)") or "").lower().startswith("listed before")})
    fin = None
    for k in (lignes[0].keys() if lignes else []):
        m = _re.search(r"as of (\d{1,2}) (\w{3}) (\d{4})", k)
        if m:
            mois = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
                    "nov": 11, "dec": 12}.get(m.group(2).lower())
            fin = f"{m.group(3)}-{mois:02d}" if mois else None
    return cas, fin or (max(c["mois"] for c in cas) if cas else None)


def flotte_fantome(reg: Path, filtre: str = TOUS) -> list[tuple[str, float]]:
    """Arraisonnements, détentions, saisies et autres actions d'États occidentaux contre des navires de la flotte fantôme
    russe, par mois. Deux relevés réunis (collecte_zenodo.py) : le relevé juridique européen (Zenodo 24800401, CC BY 4.0,
    jusqu'au 3 déc. 2026) et le jeu d'I. Bischoff (Zenodo 21068580, ODC-By, jusqu'en juin 2026). Un cas du jeu Bischoff
    déjà présent dans le relevé juridique (même navire, à un mois près) n'est compté qu'une fois.
    filtre : « saisis » (navire encore retenu ou affaire en cours), « sanctionnes » (navire sanctionné avant les faits)
    ou tous. Mois continus jusqu'à la date de mise à jour la plus récente des deux relevés."""
    cas_j, fin_j = _cas_releve_juridique(reg)
    cas_b, fin_b = _cas_bischoff(reg)

    def ecart(a: str, b: str) -> int:
        return abs((int(a[:4]) * 12 + int(a[5:7])) - (int(b[:4]) * 12 + int(b[5:7])))
    tous = list(cas_j) + [b for b in cas_b
                          if not any(b["navire"] == j["navire"] and ecart(b["mois"], j["mois"]) <= 1 for j in cas_j)]
    tous = [x for x in tous if filtre == TOUS or (filtre == "saisis" and x["saisi"])
            or (filtre == "sanctionnes" and x["sanctionne"])]
    if not tous:
        return []
    c = Counter(x["mois"] for x in tous)
    fin = max(f for f in (fin_j, fin_b, max(c)) if f)
    out, m = [], min(c)
    while m <= fin:
        out.append((m + "-01", float(c.get(m, 0))))
        m = _mois_suivant(m)
    return out


def era5_pluie30(reg: Path, point: str) -> list[tuple[str, float]]:
    """Pluie des 30 derniers jours rapportée à la normale (en %), point ERA5-Land (collecte_agro.py). Normale : moyenne
    du cumul sur la même fenêtre de 30 jours (même jour de l'année) les autres années disponibles, 5 années au moins.
    Remplace le 2026-12-04 l'adaptateur « pluie » (stations GHCN) pour les villes indiennes sans station récente."""
    from datetime import date, timedelta
    pluie = {j: v for j, v in era5(reg, point, "pluie_mm")}
    if len(pluie) < 400:
        return []
    jours = sorted(pluie)
    cumul = {}
    for j in jours:
        d = date.fromisoformat(j)
        fen = [pluie.get((d - timedelta(days=k)).isoformat()) for k in range(30)]
        if all(x is not None for x in fen):
            cumul[j] = sum(fen)
    par_jour_an: dict[str, list[tuple[int, float]]] = {}
    for j, v in cumul.items():
        par_jour_an.setdefault(j[5:], []).append((int(j[:4]), v))
    out = []
    for j, v in cumul.items():
        autres = [x for a, x in par_jour_an.get(j[5:], []) if a != int(j[:4])]
        if len(autres) >= 5:
            normale = sum(autres) / len(autres)
            # saison sèche : rapport sans signification (une averse sur une normale de 3 mm donne 800 %), omis ;
            # seuil relevé de 0,5 à 10 mm le 2026-12-04 (Calcutta fin novembre : 834 %)
            if normale >= 10:
                out.append((j, round(100 * v / normale, 1)))
    return sorted(out)


def uscinski(reg: Path, etude: str, *cles: str) -> list[tuple[str, float]]:
    """Sondages répétés de croyance au complot (Uscinski et al., PLOS ONE 2022, OSF kys8z ; registre/osf-kys8z,
    fichiers joints à la main par l'auteur le 2026-12-04). Repère de fond : quelques points en dix ans.
      uscinski:pensee                         échelle américaine ACTS (1 à 5), moyenne par année d'enquête
      uscinski:groupes:<groupe>               % d'Américains citant ce groupe comme conspirant (Freemasons, The Government…)
      uscinski:europe:<croyance>:<pays>       % (Control World, Hide Immigrants, Global Warming… ; Germany, Italy…)
    Un point = 1er juillet de l'année d'enquête (date exacte non publiée dans ces tableaux)."""
    import statistics
    d = reg / "osf-kys8z"
    if etude == "pensee":
        par_an: dict[str, list[float]] = {}
        for r in _lignes(d.parent, "osf-kys8z/Conspiracy Thinking.csv"):
            par_an.setdefault(r["year"], []).append(float(r["mean"]))
        return sorted((f"{a}-07-01", round(statistics.mean(v), 4)) for a, v in par_an.items())
    if etude == "groupes" and cles:
        return sorted((f"{r['year']}-07-01", round(100 * float(r["estimate"]), 2))
                      for r in _lignes(d.parent, "osf-kys8z/Conspirators.csv") if r.get("group") == cles[0])
    if etude == "europe" and len(cles) == 2:
        return sorted((f"{r['year']}-07-01", round(100 * float(r["estimate"]), 2))
                      for r in _lignes(d.parent, "osf-kys8z/Cross-National.csv")
                      if r.get("ct") == cles[0] and r.get("country") == cles[1])
    return []


MIN_MESSAGES_POL = 5000    # en dessous, journée mal couverte (premier relevé, panne) : omise


def pol_complot(reg: Path, mesure: str = "part") -> list[tuple[str, float]]:
    """Vocabulaire de la superconspiration (Barkun : new world order, deep state, illuminati, great reset, globalists)
    sur /pol/ de 4chan, par jour (collecte_pol.py, API officielle ; source : 4chan, https://boards.4chan.org/pol/).
    mesure : « part » (pour mille messages, défaut), « complot » (messages avec le vocabulaire), « messages » (total).
    Le jour en cours (incomplet) et les jours de moins de MIN_MESSAGES_POL messages lus sont omis."""
    from datetime import date
    aujourd_hui = date.today().isoformat()
    out = []
    for r in _lignes(reg, "pol-comptes.csv"):
        try:
            j, n, k = r["jour"], int(r["messages"]), int(r["complot"])
        except (KeyError, ValueError):
            continue
        if j >= aujourd_hui or n < MIN_MESSAGES_POL:
            continue
        out.append((j, round(1000 * k / n, 3) if mesure == "part" else float(k if mesure == "complot" else n)))
    return sorted(out)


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


MIN_ZONES_GPS = 5


def brouillage_gps(reg: Path, zone: str, mesure: str = "rouges") -> list[tuple[str, float]]:
    """Brouillage GPS quotidien (gpsjam.org, collecte_brouillage_gps.py) pour un pays (code ISO 2) ou une zone
    (zone_baltique, zone_mer_noire, zone_mediterranee_orientale, zone_golfe_ormuz, zone_mer_rouge). Mesures :
    « rouges » (défaut) = part en % des hexagones observés où plus de 10 % des avions ont une navigation dégradée ;
    « perturbees » = part en % des hexagones jaunes ou rouges (2 % et plus) ; « observees » = hexagones observés
    (couverture des avions : un pays sans vols, comme l'Ukraine, n'a pas de mesure). Jours de moins de MIN_ZONES_GPS
    hexagones observés omis (trop peu d'avions pour juger)."""
    out = []
    for r in _lignes(reg, "brouillage-gps.csv"):
        if r.get("zone") != zone:
            continue
        try:
            n, j, rr = int(r["zones_observees"]), int(r["zones_jaunes"]), int(r["zones_rouges"])
        except (KeyError, ValueError):
            continue
        if mesure == "observees":
            out.append((r["jour"], float(n)))
        elif n >= MIN_ZONES_GPS:
            out.append((r["jour"], round(100 * (rr if mesure == "rouges" else j + rr) / n, 2)))
    return sorted(out)


ad.ADAPTATEURS.update({
    "brouillage_gps": brouillage_gps,
    "flotte_fantome": flotte_fantome, "ooni_asie_centrale": ooni_asie_centrale, "era5_pluie30": era5_pluie30, "pol_complot": pol_complot, "uscinski": uscinski, "cyber_kev": cyber_kev, "cyber_nvd": cyber_nvd, "rougeole": rougeole, "era5": era5,
    "proces": proces,
})
