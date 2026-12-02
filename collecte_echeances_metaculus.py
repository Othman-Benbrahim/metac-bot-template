"""Échéances prévues des questions Metaculus de ForecastBench (vérité du champ « date limite » du banc de lecture
par règles ; preenregistrements/lecture-regles-famille1.md, amendement 2, 2026-12-02).

Pour chaque question Metaculus des jeux ForecastBench disponibles : date de résolution prévue, date de fermeture,
titre (métadonnées seules ; jamais la prévision de la communauté). Jeton METACULUS_TOKEN ; une requête toutes les
0,4 s ; une erreur n'arrête pas la collecte.

    python collecte_echeances_metaculus.py
Sortie : registre/metaculus-echeances.json
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

API = "https://www.metaculus.com/api/posts/{}/"
SORTIE = Path("registre/metaculus-echeances.json")


async def identifiants() -> dict[str, str]:
    import banc_forecastbench as fb
    out = {}
    for j in sorted(fb.jeux_candidats(date.today(), date(2024, 7, 1), n_max=80)):
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        except Exception:
            continue
        for q in qs.get("questions", []):
            if q.get("source") == "metaculus" and isinstance(q.get("id"), str):
                out.setdefault(q["id"], j)
    return out


def ecrire(questions: dict) -> None:
    SORTIE.write_text(json.dumps({"collecte_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                  "questions": questions}, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    ids = asyncio.run(identifiants())
    print(f"{len(ids)} questions Metaculus dans les jeux ForecastBench", flush=True)
    ancien = json.loads(SORTIE.read_text(encoding="utf-8"))["questions"] if SORTIE.exists() else {}
    tete = {"Authorization": f"Token {os.environ.get('METACULUS_TOKEN', '')}", "Accept": "application/json"}
    erreurs = 0
    with httpx.Client(timeout=30, headers=tete) as c:
        for i, (pid, jeu) in enumerate(sorted(ids.items())):
            if pid in ancien:
                continue
            try:
                r = c.get(API.format(pid))
                if r.status_code == 429:
                    time.sleep(30); r = c.get(API.format(pid))
                r.raise_for_status()
                p = r.json()
                q = p.get("question") or {}
                ancien[pid] = {"premier_jeu": jeu, "titre": p.get("title") or q.get("title"),
                               "resolution_prevue": q.get("scheduled_resolve_time"),
                               "fermeture_prevue": q.get("scheduled_close_time"),
                               "resolution_reelle": q.get("actual_resolve_time"), "type": q.get("type")}
            except Exception as e:
                erreurs += 1
                ancien[pid] = {"premier_jeu": jeu, "erreur": f"{type(e).__name__}"}
            time.sleep(0.4)
            if i % 50 == 0:
                print(f"{i} / {len(ids)}", flush=True)
                ecrire(ancien)          # 2026-12-02 : sauvegarde au fil de l'eau (le premier passage, coupé, a tout perdu)
    ecrire(ancien)
    print(f"{len(ancien)} questions, {erreurs} erreurs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
