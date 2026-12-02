"""Réflexion réduite de gpt-5-mini (preenregistrements/reflexion-reduite.md, 2026-12-02).

    python banc_reflexion.py selection     # 300 questions (textes seuls, sans issue) → registre/banc-reflexion-questions.json
    python banc_reflexion.py prevoir --budget 3   # deux bras par question → registre/banc-reflexion.jsonl
    python banc_reflexion.py noter          # un seul passage → registre/banc-reflexion.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

R = Path("registre")
QUESTIONS = R / "banc-reflexion-questions.json"
SORTIES = R / "banc-reflexion.jsonl"
RESULTAT = R / "banc-reflexion.json"
MARCHES = {"metaculus", "polymarket", "manifold", "kalshi", "infer"}
GRAINE = 20261206
MODELE = "azure_ai/gpt-5-mini"
BRAS = {"D": {}, "L": {"reasoning_effort": "low"}}

INVITE = """You are a professional forecaster interviewing for a job.

Your interview question is:
{q}

Question background:
{fond}


This question's outcome will be determined by the specific criteria below. These criteria have not yet been satisfied:
{crit}


Your research assistant says:
No research available.

Today is {jour}.

Before answering you write:
(a) The time left until the outcome to the question is known.
(b) The status quo outcome if nothing changed.
(c) A brief description of a scenario that results in a No outcome.
(d) A brief description of a scenario that results in a Yes outcome.

You write your rationale remembering that good forecasters put extra weight on the status quo outcome since the world changes slowly most of the time.

The last thing you write is your final answer as: "Probability: ZZ%", 0-100"""


async def selection() -> int:
    import banc_forecastbench as fb
    vus, cands = set(), []
    for l in (R / "jugement-questions.jsonl").read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        if x["source"] not in MARCHES or x["jeu"] < "2026-01-01" or x.get("issue") not in (0, 1):
            continue
        if not isinstance(x.get("horizon"), (int, float)):
            continue
        if (date.fromisoformat(x["jeu"]) + timedelta(days=int(x["horizon"]))).isoformat() > "2026-11-01":
            continue
        if (x["source"], x["id"]) in vus:
            continue
        vus.add((x["source"], x["id"]))
        cands.append(x)
    tir = random.Random(GRAINE).sample(cands, min(300, len(cands)))
    voulus = {(x["source"], x["id"]): x["jeu"] for x in tir}
    textes = {}
    for j in sorted({x["jeu"] for x in tir}):
        qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
        for q in qs["questions"]:
            k = (q.get("source"), q.get("id"))
            if isinstance(q.get("id"), str) and voulus.get(k) == j:
                crit = "\n".join(str(q.get(c) or "") for c in ("market_info_resolution_criteria", "resolution_criteria")
                                 if str(q.get(c) or "") not in ("", "N/A"))
                textes[k] = {"source": k[0], "id": k[1], "jeu": j, "question": q["question"],
                             "fond": (q.get("background") or "N/A")[:2500], "criteres": crit[:2500]}
    out = [textes[k] for k in voulus if k in textes]
    QUESTIONS.write_text(json.dumps({"tire_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                     "candidats": len(cands), "questions": out}, ensure_ascii=False, indent=0),
                         encoding="utf-8")
    print(f"{len(cands)} candidates ; {len(out)} questions retenues")
    return 0


def lire_p(texte: str) -> float | None:
    lignes = [l.strip() for l in (texte or "").strip().splitlines() if l.strip()]
    if not lignes:
        return None
    m = re.match(r"^\W*(?:final\s+answer\s*:\s*)?\W*probability\W*:\s*\**\s*(\d{1,3}(?:\.\d+)?)\s*%\W*$", lignes[-1], re.I)
    if not m or float(m.group(1)) > 100:
        return None
    return float(m.group(1)) / 100


async def prevoir(budget: float) -> int:
    import alphabet_modeles as am
    from forecasting_tools import MonetaryCostManager
    Q = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    faits = set()
    if SORTIES.exists():
        faits = {(json.loads(l)["source"], json.loads(l)["id"], json.loads(l)["bras"])
                 for l in SORTIES.read_text(encoding="utf-8").splitlines() if l.strip()}
    h = random.Random(GRAINE)
    taches = []
    for q in Q:
        ordre = list(BRAS)
        h.shuffle(ordre)
        taches += [(q, b) for b in ordre if (q["source"], q["id"], b) not in faits]
    etat = {"cumul": 0.0}
    sem, verrou = asyncio.Semaphore(8), asyncio.Lock()

    async def une(q, b, f):
        async with sem:
            if etat["cumul"] >= budget:
                return
            invite = INVITE.format(q=q["question"], fond=q["fond"], crit=q["criteres"], jour=q["jeu"])
            p, texte, cout, essais = None, "", 0.0, 0
            for essais in (1, 2):                    # une réponse illisible est rejouée une fois
                with MonetaryCostManager() as cm:
                    try:
                        texte = await am.llm(MODELE, timeout=300, allowed_tries=2, **BRAS[b]).invoke(invite)
                    except Exception as e:
                        texte = f"ERREUR {type(e).__name__}"
                    cout += float(cm.current_usage or 0)
                p = lire_p(texte)
                if p is not None:
                    break
            async with verrou:
                etat["cumul"] += cout
                f.write(json.dumps({"source": q["source"], "id": q["id"], "bras": b, "p": p, "essais": essais,
                                    "cout_usd": round(cout, 6), "longueur": len(texte)}, ensure_ascii=False) + "\n")
                f.flush()

    with SORTIES.open("a", encoding="utf-8") as f:
        await asyncio.gather(*(une(q, b, f) for q, b in taches))
    print(f"{len(taches)} prévisions demandées ; coût {etat['cumul']:.2f} $")
    return 0


def noter() -> int:
    issues = {}
    for l in (R / "jugement-questions.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            issues.setdefault((x["source"], x["id"]), x.get("issue"))
    P = {}
    for l in SORTIES.read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            P[(x["source"], x["id"], x["bras"])] = x
    Q = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    perte = lambda p, y: -math.log(max(0.01, min(0.99, p)) if y else 1 - max(0.01, min(0.99, p)))
    d, pd_, pl_, briers, manq, couts = [], [], [], {"D": [], "L": []}, {"D": 0, "L": 0}, {"D": [], "L": []}
    for q in Q:
        k = (q["source"], q["id"])
        y = issues.get(k)
        rd, rl = P.get(k + ("D",)), P.get(k + ("L",))
        for b, r in (("D", rd), ("L", rl)):
            if r:
                couts[b].append(r["cout_usd"])
                if r["p"] is None:
                    manq[b] += 1
        if y not in (0, 1) or not rd or not rl or rd["p"] is None or rl["p"] is None:
            continue
        a, c = perte(rl["p"], y), perte(rd["p"], y)
        d.append(a - c); pl_.append(a); pd_.append(c)
        briers["D"].append((rd["p"] - y) ** 2); briers["L"].append((rl["p"] - y) ** 2)
    h = random.Random(GRAINE)
    boot = sorted(sum(h.choice(d) for _ in d) / len(d) for _ in range(2000))
    cm = {b: sum(v) / len(v) for b, v in couts.items() if v}
    res = {"n_apparie": len(d), "perte_D": round(sum(pd_) / len(d), 4), "perte_L": round(sum(pl_) / len(d), 4),
           "ecart_L_moins_D": round(sum(d) / len(d), 4), "ic95": [round(boot[49], 4), round(boot[1949], 4)],
           "brier_D": round(sum(briers["D"]) / len(d), 4), "brier_L": round(sum(briers["L"]) / len(d), 4),
           "manquantes": manq, "cout_moyen_usd": {b: round(v, 5) for b, v in cm.items()},
           "rapport_cout_L_sur_D": round(cm["L"] / cm["D"], 3) if cm.get("D") else None}
    res["non_inferiorite"] = res["ic95"][1] <= 0.02
    res["economie"] = bool(res["rapport_cout_L_sur_D"] is not None and res["rapport_cout_L_sur_D"] <= 0.75)
    res["atteint"] = res["non_inferiorite"] and res["economie"]
    res["passe_le"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    RESULTAT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("selection", "prevoir", "noter"))
    a.add_argument("--budget", type=float, default=3.0)
    o = a.parse_args()
    raise SystemExit(asyncio.run(selection()) if o.mode == "selection" else
                     asyncio.run(prevoir(o.budget)) if o.mode == "prevoir" else noter())
