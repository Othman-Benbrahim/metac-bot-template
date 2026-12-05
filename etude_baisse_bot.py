"""Baisse avec le temps sur les prévisions du bot (preenregistrements/baisse-temps-bot.md, 2026-12-05).
Sans réseau, aucun modèle. Écrit registre/etude-baisse-bot.json.
    uv run python etude_baisse_bot.py
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

REG = Path("registre")
SORTIE = REG / "etude-baisse-bot.json"
F_MIN, F_MAX, H_MIN = 0.10, 0.95, 14
TRANCHES = [(0.10, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.95)]
TIRAGES, GRAINE = 5000, 20261205


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def questions(reg: Path = REG) -> list[dict]:
    jq = {}
    for x in _jsonl(reg / "jugement-questions.jsonl"):
        jq.setdefault((str(x.get("source")), str(x.get("id")), str(x.get("jeu"))), x)
    out, vus = [], set()
    for b in _jsonl(reg / "banc-jugement-alphabet.jsonl"):
        if b.get("forme") != "echeance" or b.get("exclue") or b.get("p_M") is None:
            continue
        src, ident, jeu = (str(b.get("question_id")).split(":") + ["", "", ""])[:3]
        k = (src, ident, jeu)
        if k in vus or k not in jq:
            continue
        q = jq[k]
        try:
            h = int(q.get("horizon"))
            res = date.fromisoformat(str(q.get("resolue_le"))[:10])
            j0 = date.fromisoformat(jeu)
        except (TypeError, ValueError):
            continue
        if h < H_MIN:
            continue
        vus.add(k)
        out.append({"cle": ":".join(k), "source": src, "issue": int(b["issue"]), "p_M": float(b["p_M"]),
                    "p_A": float(b["p_A"]) if b.get("p_A") is not None else None, "horizon": h, "jeu": j0, "fin": res})
    return out


def jours(q: dict, bras: str, f_lo=F_MIN, f_hi=F_MAX) -> list[tuple[float, float, float]]:
    """[(f, H, D)] pour les jours où la question est encore ouverte."""
    p0 = q[bras]
    if p0 is None:
        return []
    out = []
    dernier = min((q["fin"] - q["jeu"]).days, q["horizon"])
    for k in range(1, dernier):
        f = k / q["horizon"]
        if f_lo <= f <= f_hi:
            out.append((f, p0, 1 - (1 - p0) ** (1 - f)))
    return out


def ecart(qs: list[dict], bras: str, f_lo=F_MIN, f_hi=F_MAX) -> dict:
    d = []
    bh, bd = [], []
    for q in qs:
        j = jours(q, bras, f_lo, f_hi)
        if not j:
            continue
        h = np.mean([(H - q["issue"]) ** 2 for _, H, _ in j])
        dd = np.mean([(D - q["issue"]) ** 2 for _, _, D in j])
        d.append(dd - h)
        bh.append(h)
        bd.append(dd)
    if not d:
        return {"n_questions": 0}
    d = np.array(d)
    rng = np.random.default_rng(GRAINE)
    m = d[rng.integers(0, len(d), size=(TIRAGES, len(d)))].mean(axis=1)
    return {"n_questions": len(d), "ecart": round(float(d.mean()), 5),
            "intervalle_90": [round(float(np.quantile(m, 0.05)), 5), round(float(np.quantile(m, 0.95)), 5)],
            "brier_H": round(float(np.mean(bh)), 5), "brier_D": round(float(np.mean(bd)), 5)}


def principal() -> int:
    qs = questions()
    r = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "preenregistrement": "preenregistrements/baisse-temps-bot.md", "questions": len(qs),
         "part_de_oui": round(float(np.mean([q["issue"] for q in qs])), 3) if qs else None,
         "jours": sum(len(jours(q, "p_M")) for q in qs),
         "M": ecart(qs, "p_M"), "A": ecart(qs, "p_A"),
         "M_par_tranche": {f"{lo:.2f}-{hi:.2f}": ecart(qs, "p_M", lo, hi) for lo, hi in TRANCHES},
         "M_par_source": {s: ecart([q for q in qs if q["source"] == s], "p_M") for s in sorted({q["source"] for q in qs})}}
    iv = r["M"].get("intervalle_90")
    r["verdict"] = ("critère ATTEINT : la règle peut être proposée à l'auteur pour le bot" if iv and iv[1] < 0
                    else "critère non atteint : pas de règle de baisse pour le bot")
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
