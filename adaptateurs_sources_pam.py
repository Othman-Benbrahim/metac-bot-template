"""Adaptateur des prix alimentaires de marché du PAM (collecte_pam.py, registre/pam/annees/*.csv.gz ; décision de
l'auteur du 2026-12-11, 18 h 01).

« pam:pression »          : pour chaque mois, médiane, sur toutes les séries (pays × denrée × unité × devise), de la
                            variation sur 12 mois du prix médian de détail en monnaie locale, en % ;
« pam:pression:<ISO3> »   : idem pour un pays.
Une série n'entre dans un mois que si elle a un prix ce mois-ci et 12 mois avant. Au moins 5 séries par mois (monde) ou
2 (pays), et au moins la moitié du nombre habituel de séries (mois récents incomplets écartés). Lecture seule, aucun
réseau. Point daté du 15 du mois.
"""
from __future__ import annotations

import csv
import gzip
import statistics
from pathlib import Path

import adaptateurs as _ad


def _prix(reg: Path, pays: str | None) -> dict[tuple, dict[str, float]]:
    S: dict[tuple, dict[str, float]] = {}
    for f in sorted((reg / "pam" / "annees").glob("*.csv.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as h:
            for r in csv.DictReader(h):
                if pays and r["pays"] != pays:
                    continue
                S.setdefault((r["pays"], r["denree"], r["unite"], r["devise"]), {})[r["mois"]] = float(r["prix_median"])
    return S


def _moins12(mois: str) -> str:
    a, m = int(mois[:4]), int(mois[5:7])
    return f"{a - 1}-{m:02d}"


def pam(reg: Path, quoi: str = "pression", pays: str | None = None) -> list[tuple[str, float]]:
    if quoi != "pression":
        raise KeyError(f"pam : mesure inconnue {quoi}")
    S = _prix(reg, pays)
    par_mois: dict[str, list[float]] = {}
    for serie in S.values():
        for mois, p in serie.items():
            p0 = serie.get(_moins12(mois))
            if p0 and p0 > 0:
                par_mois.setdefault(mois, []).append(100 * (p / p0 - 1))
    mini = 2 if pays else 5
    # 2026-12-11 : les derniers mois arrivent incomplets (27 séries en décembre contre ~1 300 d'habitude, médiane faussée à
    # +142 %) ; un mois n'entre que s'il a au moins la moitié des séries de la médiane des 12 mois précédents.
    M = sorted(par_mois)
    out = []
    for i, m in enumerate(M):
        n = len(par_mois[m])
        avant = [len(par_mois[x]) for x in M[max(0, i - 12):i]]
        if n >= mini and (not avant or n >= 0.5 * statistics.median(avant)):
            out.append((f"{m}-15", round(statistics.median(par_mois[m]), 4)))
    return out


_ad.ADAPTATEURS["pam"] = pam
