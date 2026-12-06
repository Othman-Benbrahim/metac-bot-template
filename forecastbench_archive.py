"""Archivage automatique des jeux ForecastBench (piste 6 des « six pistes », décision de l'auteur du 2026-12-05, 21 h 27 ;
lancement validé le 2026-12-06, 19 h 44).

Chaque jeu de questions ForecastBench (tous les 14 jours) est gardé, questions encore ouvertes comprises : c'est le
corpus de test du générateur de variantes, des briques par famille et du registre des moments (décision du 2026-12-06,
10 h 51 : tout algorithme qui alimente le moteur de recherche se construit et se mesure sur ForecastBench).

Règles :
- licence : ForecastBench, Forecasting Research Institute, CC BY-SA 4.0 (rappelée dans chaque fichier) ;
- **jamais de cote de marché ni de prévision de foule** (règle de l'auteur) : pour les questions de marché (Polymarket,
  Kalshi, Manifold, INFER), la valeur au gel (« The market price ») est retirée ; dans les jeux de résolutions, seules les
  issues tranchées (résolues, 0 ou 1) sont gardées : une question de marché non résolue y porte le prix du jour ;
- **jamais de question de source Metaculus** (décision du 2026-12-05, 21 h 24) ;
- les séries publiques (FRED, Yahoo Finance, ACLED, SerpApi, DBnomics, Wikipédia) gardent leur dernière valeur connue :
  c'est une donnée publique, pas une prévision.

Fichiers (publics, dans le dépôt) : registre/forecastbench/questions-<jeu>.jsonl.gz et resolutions-<jeu>.jsonl.gz,
plus registre/forecastbench/index.json (jeux archivés, comptes).
    uv run python forecastbench_archive.py
"""
from __future__ import annotations

import gzip
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

DEPOT = "https://raw.githubusercontent.com/forecastingresearch/forecastbench-datasets/main/datasets"
DOSSIER = Path("registre") / "forecastbench"
LICENCE = "ForecastBench, Forecasting Research Institute, CC BY-SA 4.0"
MARCHES = {"polymarket", "kalshi", "manifold", "infer"}
EXCLUS = {"metaculus"}
RETIRES = ("source_intro",)                                  # texte d'accueil identique pour toutes les questions
ANCRE = date(2026, 10, 25)
PREMIER_ARCHIVAGE = 13                                       # environ 6 mois au premier passage
RESOLUTIONS_A_RAFRAICHIR = 26                                # les résolutions s'étoffent pendant environ un an


def jeux(aujourdhui: date, n: int) -> list[str]:
    """Les n dernières dates de jeu (tous les 14 jours, ancrées sur le 2026-10-25), la plus récente d'abord."""
    d = ANCRE
    while d + timedelta(days=14) <= aujourdhui:
        d += timedelta(days=14)
    while d > aujourdhui:
        d -= timedelta(days=14)
    return [(d - timedelta(days=14 * i)).isoformat() for i in range(n)]


def nettoyer_question(q: dict) -> dict | None:
    if q.get("source") in EXCLUS:
        return None
    x = {k: v for k, v in q.items() if k not in RETIRES}
    if q.get("source") in MARCHES:
        x.pop("freeze_datetime_value", None)
        x.pop("freeze_datetime_value_explanation", None)
    return x


def nettoyer_resolution(r: dict) -> dict | None:
    if r.get("source") in EXCLUS or not r.get("resolved") or r.get("resolved_to") not in (0, 1, 0.0, 1.0):
        return None
    return {**r, "resolved_to": int(r["resolved_to"])}


def _ecrire(f: Path, lignes: list[dict]) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "wt", encoding="utf-8") as g:
        for x in lignes:
            g.write(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n")


def lire(f: Path) -> list[dict]:
    with gzip.open(f, "rt", encoding="utf-8") as g:
        return [json.loads(l) for l in g if l.strip()]


def _get(client, url: str) -> dict | None:
    r = client.get(url)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def archiver(aujourdhui: date | None = None, client=None) -> dict:
    auj = aujourdhui or datetime.now(timezone.utc).date()
    index_f = DOSSIER / "index.json"
    try:
        index = json.loads(index_f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {"licence": LICENCE, "jeux": {}}
    premier = not index["jeux"]
    propre = client is None
    client = client or httpx.Client(timeout=90, follow_redirects=True, headers={"User-Agent": "alphabet-bot (archivage)"})
    nouveaux, rafraichis = [], []
    try:
        limite = min(jeux(auj, PREMIER_ARCHIVAGE if premier else 3))   # jeux de questions encore à récupérer
        for j in jeux(auj, RESOLUTIONS_A_RAFRAICHIR):
            fiche = index["jeux"].setdefault(j, {})
            if not fiche.get("questions") and j >= limite:
                d = _get(client, f"{DEPOT}/question_sets/{j}-llm.json")
                if d is not None:
                    Q = [x for x in (nettoyer_question(q) for q in d.get("questions", [])) if x]
                    _ecrire(DOSSIER / f"questions-{j}.jsonl.gz", Q)
                    fiche.update(questions=len(Q), archive_le=auj.isoformat(),
                                 sources=dict(sorted({s: sum(q["source"] == s for q in Q) for s in {q["source"] for q in Q}}.items())))
                    nouveaux.append(j)
            if fiche.get("questions"):
                d = _get(client, f"{DEPOT}/resolution_sets/{j}_resolution_set.json")
                if d is not None:
                    R = [x for x in (nettoyer_resolution(r) for r in d.get("resolutions", [])) if x]
                    if len(R) != fiche.get("resolutions"):
                        _ecrire(DOSSIER / f"resolutions-{j}.jsonl.gz", R)
                        fiche.update(resolutions=len(R), resolutions_le=auj.isoformat())
                        rafraichis.append(j)
            if not fiche:
                index["jeux"].pop(j)
    finally:
        if propre:
            client.close()
    index["jeux"] = dict(sorted(index["jeux"].items()))
    index["mis_a_jour"] = auj.isoformat()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    index_f.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"nouveaux": nouveaux, "resolutions_rafraichies": rafraichis, "jeux_archives": len(index["jeux"])}


if __name__ == "__main__":
    print(json.dumps(archiver(), ensure_ascii=False))
    sys.exit(0)
