"""Fond structurel des pays : gouvernance (Banque mondiale, WGI) et corruption perçue (Transparency International, CPI).

2026-12-16 : demandé par l'auteur (11 h 18, « Allez on le fait ») après lecture de la cartographie des risques
d'ExMergere : construire nous-mêmes un fond de contexte à partir des sources primaires, en les citant. Du contexte,
pas de la prévision ; rien n'entre dans la carte sans l'accord de l'auteur.

- WGI, révision 2025 : six scores de 0 à 100 (GOV_WGI_*_SC), dernière valeur publiée par pays, API de la Banque
  mondiale, licence CC BY 4.0.
- CPI : score de 0 à 100, dernière année par pays, fichier de Transparency International republié par Our World in Data
  (licence CC BY 4.0).
Aucune pondération maison : les valeurs sont gardées telles que publiées. robots.txt respecté.
Sortie : registre/fond-structurel.json.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

import politesse

SORTIE = Path("registre/fond-structurel.json")
PAYS_BM = "https://api.worldbank.org/v2/country?format=json&per_page=400"
WGI = {"va": "Voix citoyenne et responsabilité", "pv": "Stabilité politique et absence de violence",
       "ge": "Efficacité des pouvoirs publics", "rq": "Qualité de la réglementation", "rl": "État de droit",
       "cc": "Maîtrise de la corruption"}
URL_WGI = "https://api.worldbank.org/v2/country/all/indicator/GOV_WGI_{}_SC?format=json&per_page=1000&mrnev=1"
URL_CPI = "https://ourworldindata.org/grapher/corruption-perceptions-index.csv?v=1&csvType=full&useColumnShortNames=true"
CITATIONS = {
    "wgi": "Banque mondiale, Worldwide Governance Indicators (révision 2025), scores de 0 à 100, CC BY 4.0",
    "cpi": "Transparency International, Corruption Perceptions Index, via Our World in Data, CC BY 4.0",
}


def pays_reels(js) -> set[str]:
    """Codes ISO3 des pays et territoires (les agrégats régionaux sont écartés)."""
    return {p["id"] for p in (js[1] if isinstance(js, list) and len(js) > 1 else [])
            if (p.get("region") or {}).get("value") not in (None, "", "Aggregates") and len(p.get("id", "")) == 3}


def lire_wgi(js, reels: set[str]) -> dict[str, tuple[float, int]]:
    out = {}
    for r in (js[1] or []) if isinstance(js, list) and len(js) > 1 else []:
        a3, v = r.get("countryiso3code"), r.get("value")
        if a3 in reels and isinstance(v, (int, float)):
            out[a3] = (round(float(v), 1), int(r["date"]))
    return out


def lire_cpi(texte: str) -> dict[str, tuple[float, int]]:
    """Dernière année par pays ; colonnes Entity, Code, Year, puis la valeur."""
    out: dict[str, tuple[float, int]] = {}
    lecteur = csv.reader(io.StringIO(texte))
    tete = next(lecteur, [])
    try:
        ic, iy = tete.index("code"), tete.index("year")
    except ValueError:
        ic, iy = [t.lower() for t in tete].index("code"), [t.lower() for t in tete].index("year")
    iv = next(i for i in range(len(tete)) if i not in (0, ic, iy))
    for ligne in lecteur:
        if len(ligne) <= max(ic, iy, iv):
            continue
        a3 = ligne[ic]
        if len(a3) != 3 or a3.startswith("OWID"):
            continue
        try:
            an, v = int(ligne[iy]), float(ligne[iv])
        except ValueError:
            continue
        if a3 not in out or an > out[a3][1]:
            out[a3] = (v, an)
    return out


def assembler(wgi: dict[str, dict], cpi: dict[str, tuple[float, int]]) -> dict:
    pays: dict[str, dict] = {}
    for k, table in wgi.items():
        for a3, (v, an) in table.items():
            pays.setdefault(a3, {"wgi": {}, "cpi": None})["wgi"][k] = {"score": v, "annee": an}
    for a3, (v, an) in cpi.items():
        pays.setdefault(a3, {"wgi": {}, "cpi": None})["cpi"] = {"score": v, "annee": an}
    for x in pays.values():
        s = [d["score"] for d in x["wgi"].values()]
        # moyenne simple des six scores, seulement si les six sont publiés (pas de valeur estimée pour combler un vide)
        x["gouvernance"] = round(sum(s) / 6, 1) if len(s) == 6 else None
    return pays


def obtenir(c: httpx.Client, url: str, essais: int = 3) -> httpx.Response:
    """L'API de la Banque mondiale est parfois très lente : trois essais espacés avant d'abandonner."""
    import time
    for i in range(essais):
        try:
            return c.get(url).raise_for_status()
        except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
            if i == essais - 1:
                raise
            print(f"essai {i + 1} manqué ({type(e).__name__}) : {url[:90]}")
            time.sleep(20 * (i + 1))
    raise RuntimeError("inaccessible")


def principal() -> int:
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=240) as c:
        for u in (PAYS_BM, URL_CPI):
            if not politesse.autorise(c, u):
                print(f"robots.txt refuse : {u}")
                return 2
        reels = pays_reels(obtenir(c, PAYS_BM).json())
        wgi = {k: lire_wgi(obtenir(c, URL_WGI.format(k.upper())).json(), reels) for k in WGI}
        cpi = lire_cpi(obtenir(c, URL_CPI).text)
    if min(len(t) for t in wgi.values()) < 150 or len(cpi) < 150:
        print(f"trop peu de pays (WGI {[len(t) for t in wgi.values()]}, CPI {len(cpi)}) : rien d'écrit")
        return 1
    pays = assembler(wgi, cpi)
    SORTIE.write_text(json.dumps({"titre": "Fond structurel : gouvernance et corruption perçue",
                                  "acces": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                                  "citations": CITATIONS, "wgi_libelles": WGI,
                                  "gouvernance": "moyenne simple des six scores WGI (0 à 100), si les six sont publiés",
                                  "pays": pays}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"fond structurel : {len(pays)} pays (WGI {min(len(t) for t in wgi.values())}+, CPI {len(cpi)})")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
