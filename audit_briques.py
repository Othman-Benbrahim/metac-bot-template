"""Audit hebdomadaire des briques EN PRODUCTION (registre : points ouverts du 17/12, point 7 ; accord de l'auteur 19 h 44).

Question posée chaque lundi : pour chaque question traitée par le bot ces N derniers jours, une brique validée
aurait-elle dû servir, et a-t-elle servi ? Les briques sont validées sur des bancs historiques ; ce contrôle vérifie
qu'elles reconnaissent aussi les vraies questions (le 17/12, « BTC_USD », le S&P 500 avec « Nasdaq » en parenthèse et
l'inflation de Tokyo étaient ratés sans que rien ne le signale).

Repérage = mêmes fonctions de reconnaissance que le bot (aucune règle parallèle) :
- oui/non : lecture_enonce.candidat (seuils de prix) → une ligne de journal-lecture-prix.jsonl doit exister (le bot
  y écrit CHAQUE lecture tentée, retenue ou refusée, depuis le 2026-12-11) ; son absence est une ANOMALIE ;
- numériques : seuils_prix (actif de la famille calibrée et mot de clôture), indicateurs_lents (Tokyo, séries FRED
  américaines), comptes_cumules (rougeole CDC), series_date (Grand Lac Salé), resultats_entreprises (chiffre
  d'affaires) → la ligne de journal-autres.jsonl doit porter « fourchette_prix » (ou une ombre consignée). Une
  question repérée mais non servie est SIGNALÉE (causes légitimes possibles : prix trop anciens, consensus trouvé
  dans la recherche, horizon hors calibrage) ; elle n'est pas une anomalie à elle seule.
La commande sort en erreur s'il y a au moins une anomalie (le travail GitHub échoue et prévient l'auteur).

    python audit_briques.py [jours] [registre]
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

DEBUT_LECTURE_MODELE = "2026-12-11"
DEBUT_AUDIT = "2026-12-18"   # avant : erreurs déjà connues et corrigées le 17/12, rapportées comme « historique »
# date de mise en service de chaque brique numérique (avant : rien n'était attendu)
LANCEMENT = {"prix": "2026-11-20", "indicateur": "2026-11-20", "rougeole": "2026-11-20", "serie": "2026-11-30",
             "revenu": "2026-11-20", "taux": "2026-12-18"}


def _jsonl(f: Path) -> list[dict]:
    if not f.is_file():
        return []
    out = []
    for brut in f.read_text(encoding="utf-8").splitlines():
        try:
            x = json.loads(brut)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def repere_numerique(titre: str) -> str | None:
    """Nom de la brique numérique qui reconnaît ce titre (reconnaissance seule, sans lire de données), ou None."""
    import comptes_cumules as ccx
    import indicateurs_lents as ilx
    import resultats_entreprises as rex
    import seuils_prix as spx
    import series_date as sdx
    a = spx.fourchette_eligible(titre)
    if a:
        return f"prix:{a}"
    import taux_fourchette as txf
    if txf.serie_du_titre(titre):
        return f"taux:{txf.serie_du_titre(titre)}"
    if ilx._TOKYO.search(titre or ""):
        return "indicateur:tokyo"
    if ilx._US.search(titre or "") and not ilx._AILLEURS.search(titre or "") and any(rx.search(titre or "") for rx, _, _ in ilx.SERIES):
        return "indicateur:fred"
    if ccx.MOTIF_ROUGEOLE.search(titre or ""):
        return "rougeole"
    s = sdx.serie_du_titre(titre)
    if s:
        return f"serie:{s}"
    t = rex.entreprise(titre)
    if t:
        return f"revenu:{t}"
    return None


def auditer(registre: Path, jours: int = 7, aujourdhui: date | None = None) -> dict:
    import lecture_enonce as le
    fin = aujourdhui or date.today()
    debut = (fin - timedelta(days=jours)).isoformat()
    L = _jsonl(registre / "journal-lecture-prix.jsonl")
    lectures = {(str(x.get("question_id")), str(x.get("date_information"))[:10]) for x in L}
    lectures |= {("titre:" + str(x.get("titre") or ""), str(x.get("date_information"))[:10]) for x in L}

    def lue(q: str, titre: str, j: str) -> bool:
        """Lecture tentée le jour même ou la veille (passage de minuit : la lecture se fait pendant la recherche), pour
        cette question ou une question jumelle de même titre (le bot ne relit pas, il reprend sa lecture en cache)."""
        veille = (date.fromisoformat(j) - timedelta(days=1)).isoformat()
        return any(k in lectures for d in (j, veille) for k in ((q, d), ("titre:" + titre, d)))

    anomalies, signales, servis, historique = [], [], [], []
    vus = set()
    for x in _jsonl(registre / "journal-bot.jsonl"):
        j = str(x.get("date_information") or "")[:10]
        q = str(x.get("question_id") or "")
        if j < debut or x.get("publie") is False or (q, j) in vus:
            continue
        vus.add((q, j))
        code = le.candidat(x.get("titre") or "")
        if code is None:
            continue
        e = {"question_id": q, "jour": j, "titre": (x.get("titre") or "")[:140], "brique": f"seuil:{code}"}
        if j >= DEBUT_LECTURE_MODELE and not lue(q, x.get("titre") or "", j):
            (anomalies if j >= DEBUT_AUDIT else historique).append(
                {**e, "motif": "repérée mais aucune lecture tentée (journal-lecture-prix vide pour ce jour)"})
        else:
            servis.append(e)
    for x in _jsonl(registre / "journal-autres.jsonl"):
        j = str(x.get("date_information") or "")[:10]
        q = str(x.get("question_id") or "")
        if j < debut or x.get("publie") is False or x.get("type") != "numerique" or (q, j) in vus:
            continue
        vus.add((q, j))
        b = repere_numerique(x.get("titre") or "")
        if b is None:
            continue
        e = {"question_id": q, "jour": j, "titre": (x.get("titre") or "")[:140], "brique": b}
        if any(k in x for k in ("fourchette_prix", "indicateur_ombre", "resultats_entreprise_ombre")):
            servis.append(e)
        elif j < LANCEMENT[b.split(":")[0]]:
            continue                              # brique pas encore en service ce jour-là
        else:
            (signales if j >= DEBUT_AUDIT else historique).append(
                {**e, "motif": "repérée mais non servie (prix trop anciens, consensus, horizon… à vérifier)"})
    return {"du": debut, "au": fin.isoformat(), "servis": servis, "signales": signales, "anomalies": anomalies,
            "historique": historique}


def principal(argv: list[str]) -> int:
    jours = int(argv[1]) if len(argv) > 1 else 7
    registre = Path(argv[2]) if len(argv) > 2 else Path("registre")
    r = auditer(registre, jours)
    print(f"audit des briques en production, {r['du']} → {r['au']} : {len(r['servis'])} servies, "
          f"{len(r['signales'])} repérées non servies, {len(r['anomalies'])} anomalie(s), "
          f"{len(r['historique'])} manque(s) d'avant le {DEBUT_AUDIT} (déjà corrigés)")
    for k, nom in (("anomalies", "ANOMALIE"), ("signales", "signalée"), ("historique", "historique")):
        for e in r[k]:
            print(f"  {nom}", json.dumps(e, ensure_ascii=False))
    return 1 if r["anomalies"] else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
