"""Registre des moments de décision (pistes 2 et 4 des « six pistes », décision de l'auteur du 2026-12-05, 21 h 24-21 h 27 ;
étape 1 validée le 2026-12-06, 18 h 29).

Un moment = une date, un événement, une famille, un pays, la source publique qui tranchera, et la certitude de la date.
Un moment daté avec sa source de résolution, c'est une question presque écrite : la brique de recherche peut être prête
avant que la question n'arrive.

Sources (toutes publiques, déjà au dépôt sauf la deuxième) :
- calendrier_echeances.echeances : élections (Wikidata), FOMC, Bureau chinois des statistiques, Conseil de l'UE, sommets ;
- ecosystemes/banques-centrales-reunions.csv : BCE, Banque d'Angleterre, Banque du Japon (pages officielles) ;
- ecosystemes/bls-publications.csv (BLS : inflation et emploi) et registre/calendrier-eurostat.csv (Eurostat, calendrier
  ICS officiel lu chaque soir par collecte_eurostat_calendrier.py, robots.txt vérifié) ;
- arrêts de la Cour suprême des États-Unis : fin du terme (30 juin), date ESTIMÉE (la Cour ne publie pas ses jours d'arrêt
  à l'avance).
Les moments proposés par l'auteur (bouton « Proposer un moment ») restent privés sur le serveur et ne sont JAMAIS écrits
ici : registre/moments.csv est public.

    uv run python moments.py            # écrit registre/moments.csv (de J-7 à J+120)
    uv run python moments.py mesure     # mesure préenregistrée (preenregistrements/moments-decision.md), un passage
"""
from __future__ import annotations

import csv
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import calendrier_echeances as ce

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "registre" / "moments.csv"
MESURE = ICI / "registre" / "moments-mesure.json"
CHAMPS = ["date", "evenement", "famille", "pays", "source_resolution", "page", "certitude", "origine", "mots"]
FAMILLE = {"élection": "Élection", "banque centrale": "Banque centrale", "statistique": "Statistique publiée",
           "Conseil de l'UE": "Sommet, rencontre", "sommet": "Sommet, rencontre", "justice": "Justice"}
BANQUES = {"BCE": ("réunion de politique monétaire de la BCE", "EA",
                   ["European Central Bank", "ECB", "Lagarde", "euro area interest rate", "deposit facility"]),
           "BoE": ("décision du Comité de politique monétaire de la Banque d'Angleterre", "GB",
                   ["Bank of England", "BoE", "Bank Rate", "MPC"]),
           "BoJ": ("réunion de politique monétaire de la Banque du Japon", "JP", ["Bank of Japan", "BoJ", "Ueda"])}
FAMILLE_LISTE = ("Banque centrale", "Statistique publiée", "Élection", "Sommet, rencontre", "Justice", "Marché, prix",
                 "Technologie, lancement", "Loi, date butoir", "Proposé par l'auteur")
# Origines qui ont un historique (seules mesurées rétrospectivement, voir le préenregistrement)
AVEC_HISTORIQUE = {"élection", "banque centrale", "statistique", "Conseil de l'UE", "sommet"}


def sources_resolution() -> dict[str, str]:
    f = ICI / "ecosystemes" / "sources-resolution.csv"
    L = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    out = {}
    for l in L[1:]:
        p = [x.strip() for x in l.split("|")]
        if len(p) >= 2:
            out[p[0]] = p[1] + (f" ({p[2]})" if len(p) > 2 and p[2] else "")
    return out


def banques(debut: date, fin: date) -> list[dict]:
    f = ICI / "ecosystemes" / "banques-centrales-reunions.csv"
    L = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    out = []
    for l in L[1:]:
        b, d, src = [x.strip() for x in l.split("|")]
        if debut.isoformat() <= d <= fin.isoformat() and b in BANQUES:
            nom, pays, mots = BANQUES[b]
            out.append({"date": d, "type": "banque centrale", "nom": nom, "mots": mots, "pays": pays, "source": src,
                        "origine": f"calendrier officiel ({b})"})
    return out


BLS = {"cpi": ("indice des prix à la consommation des États-Unis (BLS)", ["consumer price index", "CPI", "US inflation"]),
       "emploi": ("rapport sur l'emploi des États-Unis (BLS)", ["nonfarm payrolls", "jobs report", "US unemployment rate"])}
EUROSTAT = {"inflation": ["euro area inflation", "eurozone inflation", "HICP"], "pib": ["euro area GDP", "eurozone GDP"],
            "chomage": ["euro area unemployment", "eurozone unemployment"],
            "production": ["euro area industrial production", "eurozone industrial production"],
            "commerce": ["euro area retail", "eurozone retail"]}


def statistiques(debut: date, fin: date) -> list[dict]:
    """Publications clés du BLS (ecosystemes/bls-publications.csv, pages officielles) et d'Eurostat
    (registre/calendrier-eurostat.csv, calendrier ICS officiel lu chaque soir par le serveur). Ajouté le 2026-12-06."""
    d0, d1 = debut.isoformat(), fin.isoformat()
    out = []
    f = ICI / "ecosystemes" / "bls-publications.csv"
    if f.exists():
        L = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        for l in L[1:]:
            pub, mois, d, src = [x.strip() for x in l.split("|")]
            if d0 <= d <= d1 and pub in BLS:
                nom, mots = BLS[pub]
                out.append({"date": d, "type": "statistique", "nom": f"{nom}, mois de {mois}", "mots": mots, "pays": "US",
                            "source": src, "origine": "calendrier officiel (BLS)"})
    f = ICI / "registre" / "calendrier-eurostat.csv"
    if f.exists():
        L = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        for l in L[1:]:
            p = l.split("|")
            if len(p) >= 3 and d0 <= p[0] <= d1 and p[1] in EUROSTAT:
                out.append({"date": p[0], "type": "statistique", "nom": f"Eurostat : {p[2]}", "mots": EUROSTAT[p[1]],
                            "pays": "EA", "source": "https://ec.europa.eu/eurostat/news/euro-indicators/release-calendar",
                            "origine": "calendrier officiel (Eurostat)"})
    return out


def cour_supreme(debut: date, fin: date) -> list[dict]:
    out = []
    for a in range(debut.year, fin.year + 1):
        d = date(a, 6, 30)
        if debut <= d <= fin:
            out.append({"date": d.isoformat(), "type": "justice", "nom": "fin du terme de la Cour suprême des États-Unis : "
                        "derniers arrêts attendus", "mots": ["Supreme Court", "SCOTUS"], "pays": "US",
                        "source": "https://www.supremecourt.gov/opinions/slipopinion.aspx", "certitude": "estimée",
                        "origine": "règle : fin du terme le 30 juin"})
    return out


def propre(e: dict) -> bool:
    """Écarte les fiches Wikidata défectueuses (ajouté le 2026-12-06 à 19 h, APRÈS la mesure préenregistrée, qui a été
    faite sans ce filtre) : nom réduit à un identifiant (« Q141803291 ») ou année du nom différente de l'année du moment
    (« elections to the Congress of Deputies in 2023 » daté de 2026)."""
    import re
    if e["type"] != "élection":
        return True
    nom = e.get("nom") or ""
    if re.fullmatch(r"Q\d+", nom.strip()):
        return False
    annees = set(re.findall(r"\b(19\d\d|20\d\d)\b", nom))
    return not annees or e["date"][:4] in annees


def construire(debut: date, fin: date) -> list[dict]:
    S = sources_resolution()
    E = [dict(e, origine=e.get("origine") or f"calendrier ({e['type']})") for e in ce.echeances(debut, (fin - debut).days)]
    E += banques(debut, fin) + statistiques(debut, fin) + cour_supreme(debut, fin)
    out = []
    for e in E:
        if not propre(e):
            continue
        fam = FAMILLE.get(e["type"], e["type"])
        out.append({"date": e["date"], "evenement": e["nom"], "famille": fam, "pays": e.get("pays", ""),
                    "source_resolution": S.get(fam, ""), "page": e.get("source", ""),
                    "certitude": e.get("certitude") or ("prévue" if e["type"] == "élection" else "fixe"),
                    "origine": e["origine"], "mots": "/".join(m for m in e["mots"] if m), "_type": e["type"]})
    return sorted(out, key=lambda m: (m["date"], m["famille"], m["evenement"]))


def ecrire(jour: date) -> list[dict]:
    M = construire(jour - timedelta(days=7), jour + timedelta(days=120))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS, extrasaction="ignore")
        w.writeheader()
        w.writerows(M)
    return M


# ---------- mesure préenregistrée ----------
def questions_fb() -> list[dict]:
    """Questions ForecastBench résolues de Polymarket, Manifold et INFER (jamais Metaculus)."""
    f = ICI / "registre" / "jugement-questions.jsonl"
    out = []
    for l in f.read_text(encoding="utf-8").splitlines():
        q = json.loads(l)
        if q.get("source") in ("polymarket", "manifold", "infer") and q.get("jeu") and q.get("resolue_le"):
            out.append(q)
    return out


def _index(moments: list[dict]) -> tuple[list[str], list[dict]]:
    M = sorted(moments, key=lambda m: m["date"])
    return [m["date"] for m in M], M


def au_registre(q: dict, idx: tuple[list[str], list[dict]], decalage: int = 0) -> list[dict]:
    """Moments datés entre le jeu et la résolution (dates décalées de `decalage` jours pour le témoin) dont un mot-clé
    figure dans le titre (règle calendrier_echeances.correspond)."""
    import bisect
    dates, M = idx
    a = (date.fromisoformat(q["jeu"][:10]) - timedelta(days=decalage)).isoformat()
    b = (date.fromisoformat(q["resolue_le"][:10]) - timedelta(days=decalage)).isoformat()
    return [m for m in M[bisect.bisect_left(dates, a):bisect.bisect_right(dates, b)]
            if ce.correspond(q["titre"], {"type": m["_type"], "mots": m["mots"].split("/")})]


def mesurer(Q: list[dict] | None = None, moments: list[dict] | None = None, tirages: int = 2000) -> dict:
    Q = questions_fb() if Q is None else Q
    if moments is None:
        debut = date.fromisoformat(min(q["jeu"][:10] for q in Q)) - timedelta(days=200)
        fin = date.fromisoformat(max(q["resolue_le"][:10] for q in Q)) + timedelta(days=200)
        moments = [m for m in construire(debut, fin) if m["_type"] in AVEC_HISTORIQUE and m["origine"].startswith("calendrier (")]
    idx = _index(moments)
    R = []
    for q in Q:
        vrai = au_registre(q, idx)
        temoin = au_registre(q, idx, 183)
        R.append({"source": q["source"], "id": q["id"], "vrai": bool(vrai), "temoin": bool(temoin),
                  "familles": sorted({m["famille"] for m in vrai}), "election_seule": bool(vrai) and all(m["_type"] == "élection" for m in vrai)})
    n = len(R)
    ecarts = [r["vrai"] - r["temoin"] for r in R]
    ecart = sum(ecarts) / n if n else 0.0
    rng = random.Random(20261206)
    boots = sorted(sum(ecarts[rng.randrange(n)] for _ in range(n)) / n for _ in range(tirages)) if n else [0.0]
    bas, haut = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]
    par_source = {}
    for s in sorted({r["source"] for r in R}):
        X = [r for r in R if r["source"] == s]
        par_source[s] = {"questions": len(X), "au_registre": sum(r["vrai"] for r in X), "temoin": sum(r["temoin"] for r in X)}
    familles: dict[str, int] = {}
    for r in R:
        for f in r["familles"]:
            familles[f] = familles.get(f, 0) + 1
    res = {"preenregistrement": "preenregistrements/moments-decision.md", "questions": n,
           "part_au_registre": round(sum(r["vrai"] for r in R) / n, 4) if n else 0,
           "part_temoin": round(sum(r["temoin"] for r in R) / n, 4) if n else 0,
           "ecart": round(ecart, 4), "intervalle_95": [round(bas, 4), round(haut, 4)],
           "reussite": ecart >= 0.02 and bas > 0, "par_source": par_source, "par_famille": familles,
           "elections_seules": sum(r["election_seule"] for r in R), "moments_utilises": len(moments)}
    return res


def principal(argv: list[str]) -> int:
    if argv[1:2] == ["mesure"]:
        res = mesurer()
        MESURE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "par_source"}, ensure_ascii=False))
        return 0
    M = ecrire(date.today())
    print(f"moments : {len(M)} (de J-7 à J+120) → {SORTIE}")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
