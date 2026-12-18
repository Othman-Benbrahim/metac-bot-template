"""Fond structurel des pays : gouvernance (Banque mondiale, WGI) et corruption perçue (Transparency International, CPI).

2026-12-16 : demandé par l'auteur (11 h 18, « Allez on le fait ») après lecture de la cartographie des risques
d'ExMergere : construire nous-mêmes un fond de contexte à partir des sources primaires, en les citant. Du contexte,
pas de la prévision ; rien n'entre dans la carte sans l'accord de l'auteur.

- WGI, révision 2025 : six scores de 0 à 100 (GOV_WGI_*_SC), dernière valeur publiée par pays, API de la Banque
  mondiale, licence CC BY 4.0.
- CPI : score de 0 à 100, dernière année par pays, fichier de Transparency International republié par Our World in Data
  (licence CC BY 4.0) ; 2026-12-18 (décision de l'auteur) : l'année la plus récente vient du fichier direct de TI
  (CPI2025_Results.xlsx, licence CC BY-ND 4.0 : scores repris tels quels, sans modification, avec l'attribution) ; le
  site de TI n'a pas de robots.txt (403), donc rien d'interdit selon politesse.autorise.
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
URL_CPI_TI = "https://images.transparencycdn.org/images/CPI{an}_Results.xlsx"
CITATIONS = {
    "wgi": "Banque mondiale, Worldwide Governance Indicators (révision 2025), scores de 0 à 100, CC BY 4.0",
    "cpi": "Transparency International, Corruption Perceptions Index (2012-2024 via Our World in Data, CC BY 4.0 ; "
           "année la plus récente : fichier direct de Transparency International, CC BY-ND 4.0, scores non modifiés)",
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


def lire_xlsx_feuille(contenu: bytes, nom: str) -> list[list]:
    """Lignes d'une feuille d'un classeur .xlsx, par la bibliothèque standard (zip + XML) : chaînes partagées et nombres.
    Indifférent aux espaces de noms (le fichier de TI est au format « strict », que openpyxl ne lit pas)."""
    import re
    import xml.etree.ElementTree as ET
    import zipfile

    def loc(x):
        return x.rsplit("}", 1)[-1]

    def attr(e, nom_):
        return next((v for k, v in e.attrib.items() if loc(k) == nom_), None)

    def iterloc(e, nom_):
        return (x for x in e.iter() if loc(x.tag) == nom_)
    z = zipfile.ZipFile(io.BytesIO(contenu))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rid = next(attr(f, "id") for f in iterloc(wb, "sheet") if f.get("name") == nom)
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    cible = next(r.get("Target") for r in iterloc(rels, "Relationship") if r.get("Id") == rid)
    chemin = "xl/" + cible.lstrip("/").removeprefix("xl/")
    partagees = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in iterloc(ET.fromstring(z.read("xl/sharedStrings.xml")), "si"):
            partagees.append("".join(t.text or "" for t in iterloc(si, "t")))
    lignes = []
    for row in iterloc(ET.fromstring(z.read(chemin)), "row"):
        L = {}
        for c in iterloc(row, "c"):
            col = re.match(r"[A-Z]+", c.get("r", "A")).group(0)
            k = 0
            for ch in col:
                k = k * 26 + ord(ch) - 64
            v = next(iterloc(c, "v"), None)
            if c.get("t") == "s" and v is not None:
                L[k - 1] = partagees[int(v.text)]
            elif c.get("t") == "inlineStr":
                L[k - 1] = "".join(t.text or "" for t in iterloc(c, "t"))
            elif v is not None:
                try:
                    L[k - 1] = float(v.text)
                except (TypeError, ValueError):
                    L[k - 1] = v.text
        lignes.append([L.get(i) for i in range(max(L) + 1)] if L else [])
    return lignes


def lire_cpi_ti(contenu: bytes, an: int) -> dict[str, tuple[float, int]]:
    """Feuille « CPI<an> » du fichier de TI : colonnes ISO3 et « CPI <an> score », valeurs reprises telles quelles."""
    L = lire_xlsx_feuille(contenu, f"CPI{an}")
    i_tete = next(i for i, l in enumerate(L) if "ISO3" in [str(x or "").strip() for x in l])
    tete = [str(x or "").strip() for x in L[i_tete]]
    ii, iv = tete.index("ISO3"), tete.index(f"CPI {an} score")
    out = {}
    for l in L[i_tete + 1:]:
        a3 = str(l[ii] or "").strip() if len(l) > max(ii, iv) else ""
        if len(a3) == 3 and isinstance(l[iv], float):
            out[a3] = (l[iv], an)
    return out


def fusionner_cpi(owid: dict, ti: dict) -> dict:
    """L'année la plus récente l'emporte, pays par pays."""
    out = dict(owid)
    for a3, (v, an) in ti.items():
        if a3 not in out or an >= out[a3][1]:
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
        # année suivant la dernière d'Our World in Data, chez TI directement (si publiée et lisible)
        an_ti = max((an for _, an in cpi.values()), default=2024) + 1
        u = URL_CPI_TI.format(an=an_ti)
        try:
            if politesse.autorise(c, u):
                ti = lire_cpi_ti(obtenir(c, u, essais=1).content, an_ti)
                if len(ti) >= 150:
                    cpi = fusionner_cpi(cpi, ti)
                    print(f"CPI {an_ti} : {len(ti)} pays (fichier direct de TI)")
            else:
                print(f"robots.txt refuse : {u}")
        except Exception as e:
            print(f"CPI {an_ti} direct indisponible ({type(e).__name__} {str(e)[:120]}) : Our World in Data seul")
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
