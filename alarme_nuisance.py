"""Alarme de nuisance sur les étapes actives (preenregistrements/alarme-nuisance.md, 2026-11-29).

Pour chaque étape qui change la prévision postée (pipeline, chaque famille de brique, contradicteur et garde-fou), un
test séquentiel par pari (score_registre.e_valeur) contre « l'étape ne nuit pas en moyenne ». Alarme à e ≥ 20.
Ombre : rien n'est coupé ; une alarme nouvelle est signalée à l'auteur. Le juge a son propre suivi (juge.py).

    python alarme_nuisance.py   # écrit registre/alarme-nuisance.json ; liste les alarmes nouvelles dans alarmes-nouvelles.txt
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import score_registre as sr

REG = Path("registre")
SEUIL_E = 20.0          # α = 5 %


def _lire(f: Path) -> list[dict]:
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def etapes(t: dict) -> list[tuple[str, float, float]]:
    """(étape, p avant, p après) pour les étapes qui ont changé la probabilité sur cette question."""
    out = []
    pa, pp, pb, pj = (t.get(k) for k in ("p_A", "p_pipeline", "p_brique", "p_avant_juge"))
    if pa is not None and pp is not None and pa != pp:
        out.append(("pipeline", pa, pp))
    if t.get("brique") and not t.get("brique_annulee") and pp is not None and pb is not None and pb != pp:
        out.append((f"brique:{t['brique']}", pp, pb))
    if pb is not None and pj is not None and pb != pj:
        out.append(("contradicteur_garde_fou", pb, pj))
    return out


def calculer(traces: list[dict], issues: dict[str, int]) -> dict:
    dernier = {}
    for t in traces:                                  # la dernière prévision de chaque question compte
        dernier[str(t["question_id"])] = t
    pertes: dict[str, list[float]] = {}
    for q, t in dernier.items():
        if q not in issues:
            continue
        for nom, avant, apres in etapes(t):
            pertes.setdefault(nom, []).append(sr.gain_pair(avant, apres, issues[q]))   # > 0 : l'étape a fait perdre
    m = sr.borne_gain()
    out = {}
    for nom, g in sorted(pertes.items()):
        e = sr.e_valeur(g, m)
        out[nom] = {"questions": len(g), "perte_cumulee_points": round(sum(g), 1), "e": round(e, 3),
                    "alarme": e >= SEUIL_E}
    return out


def principal(reg: Path = REG) -> int:
    issues = {}
    for x in _lire(reg / "issues.jsonl"):
        if "issue" in x:
            issues[str(x["question_id"])] = int(x["issue"])
    traces = _lire(reg / "trace-questions.jsonl")
    sortie = reg / "alarme-nuisance.json"
    avant = json.loads(sortie.read_text(encoding="utf-8")) if sortie.exists() else {}
    deja = set(avant.get("signalees", []))
    suivis = calculer(traces, issues)
    nouvelles = [n for n, s in suivis.items() if s["alarme"] and n not in deja]
    E = {"calcule_le": dt.date.today().isoformat(), "procedure": "preenregistrements/alarme-nuisance.md",
         "seuil_e": SEUIL_E, "traces": len(traces), "suivis": suivis, "signalees": sorted(deja | set(nouvelles)),
         "lecture": "perte > 0 : l'étape a fait perdre des points ; alarme = appel à regarder, l'auteur décide"}
    sortie.write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding="utf-8")
    Path("alarmes-nouvelles.txt").write_text("".join(
        f"- {n} : {suivis[n]['questions']} questions, perte cumulée {suivis[n]['perte_cumulee_points']} points, "
        f"e = {suivis[n]['e']}\n" for n in nouvelles), encoding="utf-8")
    print(json.dumps(E, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
