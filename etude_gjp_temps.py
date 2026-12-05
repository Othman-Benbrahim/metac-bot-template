"""Étude 1 sur les révisions du GJP : le temps qui passe (preenregistrements/gjp-temps-qui-passe.md, 2026-12-05).

Tourne sur le serveur Oracle (données dans ~/alphabet/donnees-externes/gjp-revisions/). Aucun modèle de langue.
Écrit registre/etude-gjp-temps.json (chiffres agrégés seulement).
    uv run --with pyarrow==26.0.0 --with pandas==2.2.3 python etude_gjp_temps.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DOSSIER = Path.home() / "alphabet" / "donnees-externes" / "gjp-revisions"
SORTIE = Path("registre") / "etude-gjp-temps.json"
MOTIF = re.compile(r"\b(before|prior to)\b|\bby\s+(\d|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|the end)", re.I)
F_MIN, F_MAX, N_MIN = 0.10, 0.95, 10
TRANCHES = [(0.10, 0.25), (0.25, 0.50), (0.50, 0.75), (0.75, 0.95)]
TIRAGES, GRAINE = 5000, 20261205


def questions_retenues(q):
    import pandas as pd
    q = q[(q.question_type == 0) & (q.n_options == 2) & (q.resolved) & (q.q_status == "closed")].copy()
    q = q[q.q_text.fillna("").str.contains(MOTIF)]
    # 2026-12-05, après le premier passage (0 question retenue) : option_labels contient les LETTRES (a, b) ; le texte
    # des options (« Yes », « No ») est dans `options`, sous la forme « (a) Yes (b) No ». Correction d'implémentation,
    # sans changer la règle préenregistrée (options « Yes » et « No »).
    def textes(o):
        return {l: t.strip().rstrip(",;").strip().lower() for l, t in re.findall(r"\(([a-e])\)\s*([^()]*)", str(o or ""))}
    tx = q.options.apply(textes)
    oui_non = tx.apply(lambda d: len(d) == 2 and sorted(v.split()[0] if v else "" for v in d.values()) == ["no", "yes"])
    q = q[oui_non].copy()
    q["lettre_oui"] = tx.loc[q.index].apply(lambda d: next(l for l, v in d.items() if v.split()[0] == "yes"))
    q["i_oui"] = q.apply(lambda x: [str(l).strip().lower() for l in x.option_labels].index(x.lettre_oui), axis=1)
    q["issue"] = (q.outcome.str.strip().str.lower() == q.lettre_oui).astype(int)
    q["echeance"] = pd.to_datetime(q.date_to_close, format="%m/%d/%y", errors="coerce")
    return q.dropna(subset=["echeance", "open_time", "cutoff_start_day"])


def jours_par_question(cd, q, groupe):
    """{ifp_id : DataFrame des jours retenus avec p_oui, f, H, D, C}."""
    import pandas as pd
    cd = cd[(cd.forecaster_group == groupe) & cd.ifp_id.isin(q.ifp_id)]
    out = {}
    for ifp, g in cd.groupby("ifp_id"):
        x = q[q.ifp_id == ifp].iloc[0]
        duree = (x.echeance - x.open_time).total_seconds()
        if duree <= 0:
            continue
        g = g[(g.day < x.cutoff_start_day) & (g.n_standing >= N_MIN)].sort_values("day").copy()
        if g.empty:
            continue
        g["p"] = g.crowd_mean.apply(lambda m: float(m[x.i_oui]))
        g["f"] = (g.day - x.open_time).dt.total_seconds() / duree
        p0, f0 = float(g.p.iloc[0]), float(g.f.iloc[0])
        g = g[(g.f >= F_MIN) & (g.f <= F_MAX) & (g.f > f0)]
        if g.empty or f0 >= 1:
            continue
        g["H"] = p0
        g["D"] = 1 - (1 - p0) ** ((1 - g.f) / (1 - f0))
        g["C"] = g.p
        g["issue"] = int(x.issue)
        out[ifp] = g[["f", "H", "D", "C", "issue"]]
    return out


def brier_q(jours, cle, f_lo=F_MIN, f_hi=F_MAX):
    v = {}
    for ifp, g in jours.items():
        h = g[(g.f >= f_lo) & (g.f <= f_hi)]
        if not h.empty:
            v[ifp] = float(((h[cle] - h.issue) ** 2).mean())
    return v


def ecart(jours, a, b, f_lo=F_MIN, f_hi=F_MAX, rng=None):
    va, vb = brier_q(jours, a, f_lo, f_hi), brier_q(jours, b, f_lo, f_hi)
    ids = sorted(set(va) & set(vb))
    if not ids:
        return {"n_questions": 0}
    d = np.array([va[i] - vb[i] for i in ids])
    rng = rng or np.random.default_rng(GRAINE)
    tir = rng.integers(0, len(d), size=(TIRAGES, len(d)))
    m = d[tir].mean(axis=1)
    return {"n_questions": len(ids), "ecart": round(float(d.mean()), 5),
            "intervalle_90": [round(float(np.quantile(m, 0.05)), 5), round(float(np.quantile(m, 0.95)), 5)],
            f"brier_{a}": round(float(np.mean([va[i] for i in ids])), 5),
            f"brier_{b}": round(float(np.mean([vb[i] for i in ids])), 5)}


def principal() -> int:
    import pandas as pd
    manquants = [f for f in ["questions.parquet"] + [f"crowd_days_y{a}.parquet" for a in range(1, 5)]
                 if not (DOSSIER / f).exists()]
    if manquants:
        print(f"données GJP absentes ({manquants}) : rien calculé")
        return 1
    q = questions_retenues(pd.read_parquet(DOSSIER / "questions.parquet"))
    cd = pd.concat([pd.read_parquet(DOSSIER / f"crowd_days_y{a}.parquet") for a in range(1, 5)], ignore_index=True)
    r = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "preenregistrement": "preenregistrements/gjp-temps-qui-passe.md",
         "source": "Kabra 2026, Zenodo 10.5281/zenodo.24846477 v1.1.0 (CC0), dérivé de GJP Data v1.0",
         "questions_avant_une_date": int(len(q)), "part_de_oui": round(float(q.issue.mean()), 3) if len(q) else None}
    for groupe in ("all", "superforecasters"):
        j = jours_par_question(cd, q, groupe)
        rg = {"questions": len(j), "jours": int(sum(len(g) for g in j.values())),
              "D_moins_H": ecart(j, "D", "H"), "C_moins_H": ecart(j, "C", "H"), "C_moins_D": ecart(j, "C", "D"),
              "D_moins_H_par_tranche": {f"{lo:.2f}-{hi:.2f}": ecart(j, "D", "H", lo, hi) for lo, hi in TRANCHES}}
        r[groupe] = rg
    c = r["all"]["D_moins_H"]
    iv = c.get("intervalle_90")
    r["verdict"] = ("règle D CANDIDATE (intervalle entièrement sous zéro) : à tester sur nos questions"
                    if iv and iv[1] < 0 else "pas de règle de décroissance (critère non atteint)")
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
