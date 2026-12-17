"""Garde-fou hebdomadaire (préenregistrement corrections-score-2026-12-17.md, partie B) : la probabilité que Metaculus a
enregistrée pour chaque question binaire est comparée à la valeur finale de nos journaux (valeur_postee.py). Un écart de
plus de 0,005 est une ALERTE : la commande sort en erreur (le travail GitHub échoue et prévient l'auteur). Aucune
correction automatique. Lecture seule.

    python controle_valeur_postee.py review.json [registre]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import valeur_postee as vp

SEUIL = 0.005


def ecarts(revue: dict, registre: Path) -> tuple[int, list[dict]]:
    """(questions comparées, écarts au-delà du seuil). La ligne de journal retenue est la dernière publiée au plus tard le
    jour de la prévision enregistrée par Metaculus."""
    table = vp.finales(registre)
    journal: dict[str, list[dict]] = {}
    for x in vp._jsonl(registre / "journal-bot.jsonl"):
        if x.get("publie") is False or x.get("p_poste") in (None, ""):
            continue
        journal.setdefault(str(x.get("question_id")), []).append(x)
    cles = vp.cles_journal(x for v in journal.values() for x in v)
    n, out = 0, []
    for q in revue.get("questions", []):
        if q.get("question_type") != "binary" or not q.get("forecast") or not q.get("forecast_time"):
            continue
        qid, jour = str(q.get("question_id")), str(q["forecast_time"])[:10]
        lignes = [x for x in journal.get(qid, []) if str(x.get("date_information") or "")[:10] <= jour]
        if not lignes:
            continue
        x = max(lignes, key=lambda z: str(z.get("date_information") or ""))
        p_mc, p_nous = float(q["forecast"]["probability_yes"]), vp.p_finale(x, table, cles)
        n += 1
        if p_nous is None or abs(p_mc - p_nous) > SEUIL:
            out.append({"question_id": qid, "titre": (q.get("title") or "")[:120], "jour": jour,
                        "metaculus": round(p_mc, 4), "journal_final": p_nous, "journal_bot": x.get("p_poste")})
    return n, out


def principal(argv: list[str]) -> int:
    revue = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    registre = Path(argv[2]) if len(argv) > 2 else Path("registre")
    n, E = ecarts(revue, registre)
    print(f"contrôle de la valeur postée : {n} questions binaires comparées, {len(E)} écart(s) > {SEUIL}")
    for e in E:
        print("  ALERTE", json.dumps(e, ensure_ascii=False))
    return 1 if E else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
