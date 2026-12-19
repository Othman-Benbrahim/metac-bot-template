"""Sonde (2026-12-19) : filtre de l'API de recherche de gov.uk et lecture des cas (copie de l'outil à brancher). À retirer."""
import re
import sys

import httpx

sys.path.insert(0, ".")
import politesse  # noqa: E402

_MOIS_EN = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], 1)}
_REF_CAS = re.compile(r"\(([A-Z]{2,4}\d{4}/\d+)\)")
_DATE_CAS = re.compile(r"\bon (\d{1,2}) (" + "|".join(_MOIS_EN) + r") (20\d\d)\b", re.I)


def lire_cas_animaux(d: dict) -> list[dict]:
    """Cas confirmés (une référence de cas, ex. AIV2026/44, dans le titre) ; zones et déclarations écartées. Date = date
    de confirmation écrite dans la description (« on 11 December 2026 »), sinon date de publication."""
    pts = []
    for x in (d or {}).get("results") or []:
        t, desc = str(x.get("title") or ""), str(x.get("description") or "")
        ref = _REF_CAS.search(t)
        if not ref:
            continue
        m = _DATE_CAS.search(desc)
        j = (f"{m.group(3)}-{_MOIS_EN[m.group(2).lower()]:02d}-{int(m.group(1)):02d}" if m
             else str(x.get("public_timestamp") or "")[:10])
        if not j:
            continue
        bas = desc.lower()
        genre = ("volailles commerciales" if "commercial poultry" in bas else "autres oiseaux captifs"
                 if "captive birds" in bas else "volailles" if "poultry" in bas else "non précisé")
        souche = (re.search(r"\bH\d+N\d+\b", desc) or re.search(r"\bH\d+N\d+\b", t))
        pts.append({"date": j, "valeur": 1.0, "titre": f"{ref.group(1)} : {t.split(' (')[0]} ; {genre}"
                                                      + (f" ; {souche.group(0)}" if souche else "")})
    return sorted({p["titre"]: p for p in pts}.values(), key=lambda p: p["date"])



with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60) as c:
    for m in ("bird-flu", "bluetongue"):
        r = c.get("https://www.gov.uk/api/search.json", params={"filter_format": "animal_disease_case",
                  "filter_disease_type": m, "count": 1000, "order": "-public_timestamp",
                  "fields": "title,description,public_timestamp,link"})
        print(m, r.status_code, "résultats bruts :", len(r.json().get("results", [])), "total :", r.json().get("total"))
        pts = lire_cas_animaux(r.json())
        print("   cas lus :", len(pts), pts[0]["date"] if pts else "-", "→", pts[-1]["date"] if pts else "-")
        for p in pts[-4:]:
            print("   ", p["date"], p["titre"][:140])
        print("   depuis le 1er oct. 2026 :", sum(1 for p in pts if p["date"] >= "2026-10-01"))
        autres = [x["title"] for x in r.json().get("results", []) if not _REF_CAS.search(x.get("title", ""))]
        print("   écartés (sans référence) :", len(autres), autres[:3])
