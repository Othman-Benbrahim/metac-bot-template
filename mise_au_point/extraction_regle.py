"""Lecture par règle des décisions de banques centrales (mise au point du 2026-12-08, après la série 1).

Les communiqués de la Fed, de la BCE, de la Banque d'Angleterre et de la Banque du Canada annoncent leur décision dans
des phrases très formatées. Une règle (expression régulière) lit le verbe (décision), la variation et le niveau du taux
suivi ; si la phrase n'a pas la forme attendue, la règle ne répond RIEN (jamais de devinette).

    uv run python mise_au_point/extraction_regle.py mise_au_point   # serveur : les 20 communiqués de la série 1

Mise au point seulement sur les 20 communiqués déjà utilisés (registre/extraction-tirage.csv) ; la mesure se fera sur
d'autres décisions, après préenregistrement. Les textes restent en mémoire ; seuls les verdicts sont affichés.
"""
from __future__ import annotations

import csv
import html as html_mod
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

TIRAGE1 = ICI / "registre" / "extraction-tirage.csv"

FRACTIONS = {"1/4": 0.25, "1/2": 0.5, "3/4": 0.75, "1/8": 0.125, "3/8": 0.375, "5/8": 0.625, "7/8": 0.875}
VERBES = {
    "hausse": r"rais\w*|increas\w*|hik\w*",
    "baisse": r"lower\w*|reduc\w*|cut\w*|decreas\w*",
    "maintien": r"maintain\w*|keep\w*|kept|held|hold\w*|leav\w*|left|unchanged",
}
NOMBRE = r"\d+(?:\.\d+)?(?:-\d/\d)?|\d/\d"


def texte(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", html)
    t = html_mod.unescape(re.sub(r"<[^>]+>", " ", html))
    t = t.replace("’", "'").replace("–", "-").replace("—", "-").replace("−", "-")
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def nombre(s: str) -> float:
    s = s.strip()
    if s in FRACTIONS:
        return FRACTIONS[s]
    if "-" in s:
        e, f = s.split("-", 1)
        return int(e) + FRACTIONS[f]
    return float(s)


def sens(verbe: str) -> str | None:
    for d, motif in VERBES.items():
        if re.fullmatch(motif, verbe, re.I):
            return d
    return None


def variation(s: str | None) -> float | None:
    """« 25 basis points » → 0.25 ; « 1/4 percentage point » → 0.25 ; « 0.25 percentage points » → 0.25."""
    if not s:
        return None
    m = re.match(r"(\d+)\s*basis points?", s)
    if m:
        return int(m.group(1)) / 100
    m = re.match(r"(" + NOMBRE + r")\s*(?:percentage points?|points?)", s)
    return nombre(m.group(1)) if m else None


def fiche(decision: str | None, var: float | None, taux: float | None, phrase: str) -> dict | None:
    if decision is None or taux is None:
        return None
    if decision == "maintien":
        var = 0.0
    if var is None:
        return None
    return {"decision": decision, "variation_points": var, "taux": taux, "phrase": phrase}


def lire_fed(t: str) -> dict | None:
    m = re.search(r"decided to (\w+) the target range for the federal funds rate"
                  r"(?: by ((?:" + NOMBRE + r") percentage points?|\d+ basis points?))?"
                  r" (?:at|to) (" + NOMBRE + r") to (" + NOMBRE + r") percent", t)
    if not m:
        return None
    return fiche(sens(m.group(1)), variation(m.group(2)), nombre(m.group(4)), m.group(0))


def lire_bce(t: str) -> dict | None:
    d = re.search(r"decided to (\w+) the three key ECB interest rates(?: (unchanged))?(?: by (\d+ basis points?))?", t)
    if not d:
        return None
    verbe = "unchanged" if d.group(2) else d.group(1)
    # niveau : « the deposit facility rate … (to|at) 2.00% » ou « interest rates on the deposit facility, … will … X%, Y% »
    n = (re.search(r"deposit facility rate[^.%]{0,160}? (?:to|at) (\d+\.\d+) ?%", t)
         or re.search(r"interest rates on the deposit facility, the main refinancing operations and the marginal lending"
                      r" facility will [^.%]{0,60}?(\d+\.\d+) ?%", t))
    if not n:
        return None
    return fiche(sens(verbe), variation(d.group(3)), float(n.group(1)), d.group(0) + " … " + n.group(0))


def lire_boe(t: str) -> dict | None:
    m = re.search(r"voted (?:by a majority of [\d-]+|unanimously) to (\w+) Bank Rate"
                  r"(?: by ((?:" + NOMBRE + r") percentage points?))?,? (?:to|at) (\d+(?:\.\d+)?) ?%", t)
    if not m:
        return None
    return fiche(sens(m.group(1)), variation(m.group(2)), float(m.group(3)), m.group(0))


def lire_boc(t: str) -> dict | None:
    m = re.search(r"Bank of Canada today (\w+) its target for the overnight rate"
                  r"(?: by (\d+ basis points?))? (?:to|at) (\d+(?:\.\d+)?) ?%", t)
    if not m:
        return None
    return fiche(sens(m.group(1)), variation(m.group(2)), float(m.group(3)), m.group(0))


REPERES = {"fed": ["target range for the federal funds rate", "decided to", "percent"],
           "bce": ["three key ECB interest rates", "deposit facility", "decided to"],
           "boe": ["Bank Rate", "voted", "MPC"],
           "boc": ["target for the overnight rate", "Bank of Canada today"]}

LECTEURS = {"fed": lire_fed, "bce": lire_bce, "boe": lire_boe, "boc": lire_boc}


def juste(f: dict, v: dict) -> bool:
    return (f["decision"] == v["decision"]
            and abs(abs(f["variation_points"]) - abs(float(v["variation"]))) < 1e-6
            and abs(f["taux"] - float(v["taux_apres"])) < 1e-6)


def mise_au_point() -> int:
    from mise_au_point.extraction_population import Lecteur, lire_csv
    lec = Lecteur()
    bilan = {"justes": 0, "fausses": 0, "sans_reponse": 0, "illisibles": 0}
    for c in lire_csv(TIRAGE1):
        h = lec.lire(c["url"])
        if not h:
            bilan["illisibles"] += 1
            print(f"{c['banque']} {c['date']} : page illisible")
            continue
        f = LECTEURS[c["banque"]](texte(h))
        if f is None:
            bilan["sans_reponse"] += 1
            t = texte(h)
            reperes = ", ".join(f"« {r} » {'oui' if r in t else 'non'}" for r in REPERES[c["banque"]])
            print(f"{c['banque']} {c['date']} : SANS RÉPONSE ({len(t.split())} mots ; {reperes})")
            continue
        ok = juste(f, c)
        bilan["justes" if ok else "fausses"] += 1
        print(f"{c['banque']} {c['date']} : {'juste' if ok else 'FAUSSE'}"
              + ("" if ok else f" (règle : {f['decision']} {f['variation_points']} {f['taux']} | vérité : "
                               f"{c['decision']} {c['variation']} {c['taux_apres']})"))
    print(f"BILAN règle seule : {bilan}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["mise_au_point"]:
        sys.exit(mise_au_point())
    print(__doc__)
    sys.exit(1)
