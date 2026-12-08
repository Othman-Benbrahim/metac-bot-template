"""Dépôts officiels de la SEC (EDGAR) dans l'index de recherche (2026-12-08, accord de l'auteur à 12 h 33).
À ne pas confondre avec collecte_edgar.py (résultats trimestriels, API companyfacts), qui partage le même secret.

Pourquoi : un dossier d'introduction en Bourse ou de fusion déposé à la SEC est un signal avancé pour les questions
« X entrera-t-elle en Bourse ? », « le rachat de Y aboutira-t-il ? ». Environ 1 % des questions ForecastBench : pas de
brique dédiée, seulement l'entrée des dépôts dans l'index (espace « officiel », séparé de l'actualité pour ne pas la
noyer), où la recherche normale les trouve.

Source : l'index quotidien public d'EDGAR (/Archives/edgar/daily-index/AAAA/QTRn/form.AAAAMMJJ.idx), publié chaque nuit
après 22 h (heure de New York). Une requête par jour ouvré, pause d'une seconde (limite de la SEC : 10 par seconde).
La SEC exige un identifiant avec une adresse de contact : elle est lue dans le secret SEC_CONTACT_EMAIL du serveur, jamais
écrite dans le dépôt (même secret que collecte_edgar.py). Sans elle, rien n'est collecté. robots.txt vérifié (politesse.autorise).

Gardé : le nom de l'entreprise, le type de document, la date et le lien du dépôt — jamais le contenu.
État privé : ~/alphabet/recherche/depots-sec.json (120 jours).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ICI = Path(__file__).resolve().parent
ETAT = Path(os.environ.get("ALPHABET_BASE") or Path.home() / "alphabet") / "recherche" / "depots-sec.json"
BASE = "https://www.sec.gov/Archives/"
GARDE_JOURS = 120
RATTRAPAGE = 7               # jours en arrière relus s'ils manquent (week-ends et jours fériés : pas d'index)

# Types de documents gardés, avec leur sens en clair. Les amendements (S-1/A…) sont écartés : trop de bruit.
FORMES = {
    "S-1": "dossier d'introduction en Bourse",
    "F-1": "dossier d'introduction en Bourse (société étrangère)",
    "424B4": "prospectus définitif (prix de l'offre fixé)",
    "S-4": "émission d'actions pour une fusion ou un échange",
    "SC TO-T": "offre publique d'achat lancée par un tiers",
    "PREM14A": "projet de convocation au vote d'une fusion",
    "DEFM14A": "convocation au vote d'une fusion",
}
LIGNE = re.compile(r"^(?P<forme>\S.*?)\s{2,}(?P<societe>\S.*?)\s{2,}(?P<cik>\d+)\s{2,}"
                   r"(?P<date>\d{8}|\d{4}-\d{2}-\d{2})\s{2,}(?P<fichier>\S+)\s*$")


def ua() -> str | None:
    c = os.environ.get("SEC_CONTACT_EMAIL", "").strip()
    return f"alphabet-situationnel recherche-non-commerciale {c}" if c else None


def url_index(j: date) -> str:
    return f"{BASE}edgar/daily-index/{j.year}/QTR{(j.month - 1) // 3 + 1}/form.{j:%Y%m%d}.idx"


def analyser(texte: str) -> list[dict]:
    """Lignes de form.idx gardées (types de FORMES), dans l'ordre du fichier."""
    out = []
    for l in texte.splitlines():
        m = LIGNE.match(l)
        if not m or m["forme"].strip() not in FORMES:
            continue
        d = m["date"]
        d = f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else d
        societe = re.sub(r"\s+", " ", m["societe"]).strip()
        out.append({"forme": m["forme"].strip(), "societe": societe, "cik": m["cik"], "date": d,
                    "lien": BASE + m["fichier"]})
    return out


def jours_a_lire(auj: date, lus: set[str]) -> list[date]:
    """Jours ouvrés des RATTRAPAGE derniers jours, hier compris (l'index du jour paraît la nuit), pas encore lus."""
    J = [auj - timedelta(days=k) for k in range(1, RATTRAPAGE + 1)]
    return sorted(j for j in J if j.weekday() < 5 and j.isoformat() not in lus)


def documents(etat_f: Path = ETAT) -> list[dict]:
    try:
        etat = json.loads(etat_f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [{"lien": l, "titre": f"{d['societe']} : {FORMES.get(d['forme'], d['forme'])} ({d['forme']})",
             "date": d["date"], "source": "SEC EDGAR", "genre": "officiel"} for l, d in etat.get("depots", {}).items()]


def principal() -> int:
    agent = ua()
    if not agent:
        print(json.dumps({"erreur": "SEC_CONTACT_EMAIL absent : rien de collecté (la SEC exige une adresse de contact)"}))
        return 0
    import httpx
    import politesse
    try:
        etat = json.loads(ETAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        etat = {}
    lus, depots = set(etat.get("jours_lus", [])), etat.setdefault("depots", {})
    auj = date.today()
    bilan = {"jours_lus": 0, "sans_index": 0, "nouveaux": 0, "erreurs": 0}
    with httpx.Client(follow_redirects=True, headers={"User-Agent": agent, "Accept-Encoding": "gzip, deflate"}) as c:
        if not politesse.autorise(c, BASE):
            print(json.dumps({"erreur": "robots.txt refuse /Archives/"}))
            return 0
        for j in jours_a_lire(auj, lus):
            try:
                r = c.get(url_index(j), timeout=60)
            except httpx.HTTPError:
                bilan["erreurs"] += 1
                continue
            time.sleep(1)
            if r.status_code == 404:          # jour férié, ou index pas encore publié (hier, trop tôt)
                if (auj - j).days >= 2:
                    lus.add(j.isoformat())
                bilan["sans_index"] += 1
                continue
            if r.status_code != 200:
                bilan["erreurs"] += 1
                continue
            for d in analyser(r.text):
                if d["lien"] not in depots:
                    depots[d["lien"]] = {k: d[k] for k in ("forme", "societe", "cik", "date")}
                    bilan["nouveaux"] += 1
            lus.add(j.isoformat())
            bilan["jours_lus"] += 1
    limite = (auj - timedelta(days=GARDE_JOURS)).isoformat()
    etat["depots"] = {l: d for l, d in depots.items() if d["date"] >= limite}
    etat["jours_lus"] = sorted(x for x in lus if x >= limite)
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=1), encoding="utf-8")
    bilan["depots_gardes"] = len(etat["depots"])
    print(json.dumps(bilan, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ICI))
    sys.exit(principal())
