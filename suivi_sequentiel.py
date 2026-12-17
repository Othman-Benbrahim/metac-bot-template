"""Suivi « valide à tout moment » des prévisions publiées (2026-12-05).

Décision de l'auteur du 2026-12-05, 7 h 20 (« oui »), après la veille du jour (anywatch, Imanov, MPL-2.0) et la
question Palisades : le taux de réussite passé de 63 % à 56 % sur UNE question montrait qu'on jugeait à l'œil sur
quelques questions. Ces tests (e-processus par pari, Waudby-Smith et Ramdas) se lisent après chaque résolution sans
que le risque de fausse alerte (5 %) grandisse avec le nombre de regards. Aucune prévision n'est touchée.

Trois suivis, sur les questions BINAIRES publiées et résolues, dans l'ordre où leurs issues ont été constatées
(registre/issues.jsonl, champ constatee_le) :
1. bras M contre bras A (modèle seul), APPARIÉS sur les questions où les deux ont une probabilité : écart moyen de
   Brier M − A (négatif = M meilleur), test bilatéral de « écart nul » ;
2. Brier des prévisions publiées contre 0,25 (toujours répondre 50 %) : test bilatéral ;
3. taux de réussite (prévision du bon côté de 50 %) : suite de confiance à 95 %, valide à tout moment.
Le Brier est borné dans [0, 1] (condition des tests) ; la perte log ne l'est pas.

Écrit registre/suivi-sequentiel.json (repris par la page Metaculus).
    uv run python suivi_sequentiel.py

anywatch est COPIÉ dans tiers/anywatch (MPL-2.0, sans modification ; voir tiers/anywatch/__init__.py).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tiers"))
REG = Path("registre")
SORTIE = REG / "suivi-sequentiel.json"
ALPHA = 0.05


def _jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for l in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(l))
        except ValueError:
            continue
    return out


def _p(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if 0.0 <= v <= 1.0 else None


def questions(reg: Path = REG) -> list[dict]:
    """Une ligne par question binaire publiée et résolue : p publiée, p de A et de M, issue, ordre de constat."""
    issues = {}
    for x in _jsonl(reg / "issues.jsonl"):
        if "issue" in x and str(x.get("question_id")):
            issues[str(x["question_id"])] = x
    dernieres: dict[str, dict] = {}
    for d in _jsonl(reg / "journal-bot.jsonl"):
        q = str(d.get("question_id"))
        if q in issues and d.get("publie") in (True, "True", "true"):
            dernieres[q] = d                              # dernière prévision publiée (le journal est chronologique)
    import valeur_postee as vp          # 2026-12-17 : probabilité RÉELLEMENT postée (après juge et briques)
    finales, cles = vp.finales(reg), vp.cles_registre(reg)
    out = []
    for q, d in dernieres.items():
        p = _p(vp.p_finale(d, finales, cles)) if d.get("p_poste") not in (None, "") else None
        if p is None:
            continue
        m = d.get("bras_M") if isinstance(d.get("bras_M"), dict) else {}
        a = (d.get("bras") or {}).get("A") if isinstance(d.get("bras"), dict) else None
        out.append({"question_id": q, "issue": int(issues[q]["issue"]), "p": p,
                    "p_A": _p((a or {}).get("p")), "p_M": _p(m.get("p")) if m.get("statut") != "erreur" else None,
                    "constatee_le": str(issues[q].get("constatee_le") or "")})
    return sorted(out, key=lambda x: (x["constatee_le"], x["question_id"]))


def suivre(qs: list[dict]) -> dict:
    from anywatch.sequential import BettingCS, PairedDifferenceEProcess, sequential_mean_test
    r: dict = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "alpha": ALPHA,
               "outil": "anywatch 0.1.0 (Imanov, MPL-2.0) ; e-processus par pari, Waudby-Smith et Ramdas",
               "questions": len(qs)}
    paires = [x for x in qs if x["p_A"] is not None and x["p_M"] is not None]
    bm = [(x["p_M"] - x["issue"]) ** 2 for x in paires]
    ba = [(x["p_A"] - x["issue"]) ** 2 for x in paires]
    s1 = {"n": len(paires)}
    if paires:
        t = PairedDifferenceEProcess(margin=0.0, alternative="two-sided", alpha=ALPHA).update(bm, ba)
        s1.update(ecart_brier_M_moins_A=round(t.estimate, 4), p_valeur_tout_moment=round(min(1.0, t.anytime_pvalue), 4),
                  tranche=t.rejected,
                  verdict=("M meilleur que A" if t.rejected and t.estimate < 0 else
                           "M moins bon que A" if t.rejected else "pas encore tranché"))
    r["M_contre_A"] = s1
    b = [(x["p"] - x["issue"]) ** 2 for x in qs]
    s2 = {"n": len(b)}
    if b:
        t2 = sequential_mean_test(b, null_mean=0.25, alternative="two-sided", alpha=ALPHA)
        s2.update(brier_moyen=round(t2.estimate, 4), p_valeur_tout_moment=round(min(1.0, t2.anytime_pvalue), 4),
                  tranche=t2.rejected,
                  verdict=("meilleur que répondre 50 %" if t2.rejected and t2.estimate < 0.25 else
                           "moins bon que répondre 50 %" if t2.rejected else "pas encore tranché"))
    r["brier_contre_50"] = s2
    ok = [1.0 if (x["p"] >= 0.5) == bool(x["issue"]) else 0.0 for x in qs]
    s3 = {"n": len(ok)}
    if ok:
        cs = BettingCS(alpha=ALPHA, grid_size=1000).update(ok)
        lo, hi = cs.interval
        s3.update(taux=round(sum(ok) / len(ok), 3), intervalle_95_tout_moment=[round(lo, 3), round(hi, 3)])
    r["taux_reussite"] = s3
    return r


def principal() -> int:
    r = suivre(questions())
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    m, b, t = r["M_contre_A"], r["brier_contre_50"], r["taux_reussite"]
    print(f"M contre A : {m.get('n')} paires, {m.get('verdict', '—')} ; Brier publié : {b.get('brier_moyen')} "
          f"({b.get('verdict', '—')}) ; réussite {t.get('taux')} {t.get('intervalle_95_tout_moment')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
