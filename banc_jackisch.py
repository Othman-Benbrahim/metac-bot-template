"""Règle de Jackisch : P = B + C (I − B) (preenregistrements/jackisch-confiance.md, 2026-12-02). Un passage par essai.

    python banc_jackisch.py rapide --budget 0.5   # C noté après coup sur le banc aveugle (exploratoire)
    python banc_jackisch.py neuf --n 300 --budget 3   # nouveau banc aveugle, p et C dans le même appel (décisionnel)
    python banc_jackisch.py resumer               # recalcule les deux résumés

Registres : registre/banc-jackisch-rapide.jsonl, registre/banc-jackisch.jsonl ; résumé : registre/banc-jackisch.json.
B n'est jamais montré au modèle ; l'issue non plus.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import random
import sys
from datetime import date, datetime, timezone
from pathlib import Path

REGISTRE = Path("registre")
AVEUGLE = REGISTRE / "banc-aveugle.jsonl"
RAPIDE = REGISTRE / "banc-jackisch-rapide.jsonl"
NEUF = REGISTRE / "banc-jackisch.jsonl"
RESUME = REGISTRE / "banc-jackisch.json"
MODELE = "azure_ai/gpt-5-mini"
DIMENSIONS = ("quantite_preuves", "qualite_preuves", "expertise", "previsibilite")
FAMILLES = ("acled", "fred", "dbnomics")
GRAINE = 20261202

CONSIGNE_CONFIANCE = """Évalue la CONFIANCE ANALYTIQUE qu'on peut accorder au jugement probabiliste ci-dessous (pas la
probabilité elle-même), selon quatre dimensions notées de 0 à 100 :
- quantite_preuves : y a-t-il assez d'informations pertinentes pour fonder un jugement propre à ce cas ?
- qualite_preuves : les données et sources sont-elles fiables, récentes, indépendantes, recoupées, diagnostiques ?
- expertise : le raisonnement montre-t-il une compréhension suffisante du sujet, des acteurs et des mécanismes ?
- previsibilite : ce type d'événement est-il assez régulier et structuré pour être prévu à partir de ces informations ?
Rends UNIQUEMENT un objet JSON : {"quantite_preuves": n, "qualite_preuves": n, "expertise": n, "previsibilite": n}"""


def borner(p: float) -> float:
    return min(0.99, max(0.01, float(p)))


def logit(p: float) -> float:
    p = borner(p)
    return math.log(p / (1 - p))


def regles(B: float, I: float, C: float) -> dict:
    B, I, C = borner(B), borner(I), min(1.0, max(0.0, C))
    sig = lambda z: 1 / (1 + math.exp(-z))
    return {"B": B, "I": I, "FIXE_lin": B + 0.5 * (I - B), "FIXE_log": sig(0.5 * logit(I) + 0.5 * logit(B)),
            "VAR_lin": B + C * (I - B), "VAR_log": sig(logit(B) + C * (logit(I) - logit(B)))}


def confiance(r: dict) -> float | None:
    try:
        v = [min(100.0, max(0.0, float(r[d]))) for d in DIMENSIONS]
    except (KeyError, TypeError, ValueError):
        return None
    return sum(v) / len(v) / 100


def perte(p: float, y: int) -> float:
    p = borner(p)
    return -math.log(p if y == 1 else 1 - p)


def resumer_fichier(chemin: Path, cle_i: str) -> dict:
    if not chemin.exists():
        return {"n": 0}
    L = [json.loads(l) for l in chemin.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok = [x for x in L if x.get("issue") in (0, 1) and x.get(cle_i) is not None and x.get("C") is not None
          and x.get("p_B") is not None and not x.get("exclue")]
    if not ok:
        return {"n": 0}
    for x in ok:
        x["_r"] = regles(x["p_B"], x[cle_i], x["C"])
    noms = ("B", "I", "FIXE_lin", "FIXE_log", "VAR_lin", "VAR_log")
    moy = lambda xs, k: round(sum(perte(x["_r"][k], x["issue"]) for x in xs) / len(xs), 4)
    out = {"n": len(ok), "perte_log": {k: moy(ok, k) for k in noms},
           "C_moyen": round(sum(x["C"] for x in ok) / len(ok), 3)}
    jeux = sorted({x["jeu"] for x in ok})
    par_jeu = {j: [x for x in ok if x["jeu"] == j] for j in jeux}
    rng = random.Random(GRAINE)
    for a, b in (("VAR_log", "FIXE_log"), ("VAR_log", "B")):
        d = sum(perte(x["_r"][a], x["issue"]) - perte(x["_r"][b], x["issue"]) for x in ok) / len(ok)
        tirs = []
        for _ in range(2000):
            xs = [x for j in (rng.choice(jeux) for _ in jeux) for x in par_jeu[j]]
            tirs.append(sum(perte(x["_r"][a], x["issue"]) - perte(x["_r"][b], x["issue"]) for x in xs) / len(xs))
        tirs.sort()
        out[f"{a}_moins_{b}"] = {"diff": round(d, 4), "ic95": [round(tirs[49], 4), round(tirs[1949], 4)],
                                 "jeux": len(jeux)}
    if "famille" in ok[0]:
        out["par_famille"] = {f: {"n": len(xs), "C_moyen": round(sum(x["C"] for x in xs) / len(xs), 3),
                                  "perte_log": {k: moy(xs, k) for k in noms}}
                              for f in FAMILLES if (xs := [x for x in ok if x.get("famille") == f])}
    erreurs = [abs(x[cle_i] - x["issue"]) for x in ok]
    cs = [x["C"] for x in ok]
    mc, me = sum(cs) / len(cs), sum(erreurs) / len(erreurs)
    cov = sum((c - mc) * (e - me) for c, e in zip(cs, erreurs))
    var = math.sqrt(sum((c - mc) ** 2 for c in cs) * sum((e - me) ** 2 for e in erreurs)) or 1
    out["correlation_C_erreur_I"] = round(cov / var, 3)
    return out


def resumer() -> dict:
    r = {"calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
         "rapide_exploratoire": resumer_fichier(RAPIDE, "p_aveugle"),
         "neuf_decisionnel": resumer_fichier(NEUF, "p_I"),
         "critere": "neuf : VAR_log − FIXE_log, IC 95 % par blocs de jeu entièrement sous 0"}
    n = r["neuf_decisionnel"]
    if n.get("n"):
        r["atteint"] = n["VAR_log_moins_FIXE_log"]["ic95"][1] < 0
    RESUME.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1)[:3000])
    return r


async def rapide(budget: float) -> int:
    import alphabet_modeles as am
    import alphabet_pipeline as ap
    from forecasting_tools import MonetaryCostManager
    faits = {json.loads(l)["question_id"] for l in RAPIDE.read_text(encoding="utf-8").splitlines() if l.strip()} \
        if RAPIDE.exists() else set()
    L = [json.loads(l) for l in AVEUGLE.read_text(encoding="utf-8").splitlines() if l.strip()]
    cumul = 0.0
    with RAPIDE.open("a", encoding="utf-8") as f:
        for x in L:
            if x["question_id"] in faits or x.get("exclue") or x.get("p_aveugle") is None:
                continue
            if cumul >= budget:
                print(f"Plafond atteint ({cumul:.2f} $)."); break
            texte = (f"QUESTION : {x['titre'][:1500]}\n\nJUGEMENT (raison donnée par le prévisionniste, qui n'a vu "
                     f"aucun taux de base) : {x.get('raison_aveugle', '')}\n\n{CONSIGNE_CONFIANCE}")
            with MonetaryCostManager() as cm:
                try:
                    r = ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=300, allowed_tries=2).invoke(texte))
                    notes, C = {d: r.get(d) for d in DIMENSIONS}, confiance(r)
                except Exception as e:
                    notes, C = {"erreur": f"{type(e).__name__}"}, None
                cout = float(cm.current_usage or 0)
            cumul += cout
            f.write(json.dumps({"question_id": x["question_id"], "jeu": x["jeu"], "issue": x["issue"],
                                "p_B": x["p_B"], "p_aveugle": x["p_aveugle"], "exclue": False, "notes": notes, "C": C,
                                "modele": MODELE, "cout_usd": round(cout, 5)}, ensure_ascii=False) + "\n")
            f.flush()
    print(f"Coût {cumul:.2f} $.")
    resumer()
    return 0


async def neuf(n: int, budget: float) -> int:
    import alphabet_modeles as am
    import alphabet_pipeline as ap
    import alphabet_retro as ar
    import banc_a as ba
    import banc_aveugle as bv
    import banc_forecastbench as fb
    from forecasting_tools import MonetaryCostManager
    if not ar.recherche_bornee_disponible():
        print("Il faut une recherche bornable dans le temps (EXA_API_KEY ou TINYFISH_API_KEY). Rien n'est lancé.")
        return 1
    exclus = bv.lus_par_un_modele()
    exclus |= {json.loads(l)["question_id"] for l in AVEUGLE.read_text(encoding="utf-8").splitlines() if l.strip()}
    deja = {json.loads(l)["question_id"] for l in NEUF.read_text(encoding="utf-8").splitlines() if l.strip()} \
        if NEUF.exists() else set()
    jeux = sorted(fb.jeux_candidats(date.today(), date.fromisoformat(ba.APRES), n_max=26))
    tous = []
    for j in jeux:
        try:
            qs = await fb._json(f"{fb.DEPOT}/question_sets/{j}-llm.json")
            rs = await fb._json(f"{fb.DEPOT}/resolution_sets/{j}_resolution_set.json")
        except Exception as e:
            print(f"Jeu {j} indisponible : {type(e).__name__}"); continue
        for i in fb.apparier(qs, rs, FAMILLES):
            x = fb.construire(i, j)
            fam = str(x.get("source") or i.get("source") or "").lower()
            if fam not in FAMILLES:
                continue
            if fam == "acled" and fb.facteur_acled(x["titre"]) != 1.0:
                continue
            if x["qid"] in exclus and x["qid"] not in deja:
                continue
            tous.append((ba.rang(x["qid"]), j, fam, x))
    tous.sort(key=lambda t: t[0])
    print(f"{len(tous)} questions candidates jamais lues ; on en prend {n} au plus.")
    faites, cumul, pire = 0, 0.0, 0.0
    with NEUF.open("a", encoding="utf-8") as f:
        for rg, j, fam, x in tous:
            if faites >= n:
                break
            if x["qid"] in deja:
                continue
            if fb.depasse(cumul, pire, budget):
                print(f"Plafond atteint : {cumul:.2f} $."); break
            with MonetaryCostManager() as cm:
                vue = await fb.vue_calculee(x, x["_q"], j)
                if not vue or vue.get("frequence") is None:
                    continue
                releve = (x.get("_releve") or {}).get("points") or []
                info = datetime.fromisoformat(j).replace(tzinfo=timezone.utc)
                try:
                    rech = await ar.chercher_avant(x["titre"], info)
                except Exception as e:
                    rech = f"(recherche indisponible : {type(e).__name__})"
                consigne = bv.consigne_aveugle(x, vue, releve, rech, j)
                debut = consigne.rindex("Rends UNIQUEMENT un objet JSON")
                consigne = consigne[:debut] + (
                    "Donne aussi la CONFIANCE ANALYTIQUE dans ton propre jugement (pas la probabilité), quatre notes de "
                    "0 à 100 : quantite_preuves (assez d'informations propres au cas ?), qualite_preuves (fiables, "
                    "récentes, recoupées, diagnostiques ?), expertise (compréhension du sujet et des mécanismes ?), "
                    "previsibilite (ce type d'événement est-il assez régulier pour être prévu ?).\n"
                    'Rends UNIQUEMENT un objet JSON : {"p": nombre entre 0,01 et 0,99, "raison": "une phrase", '
                    '"connait_issue": true ou false, "quantite_preuves": n, "qualite_preuves": n, "expertise": n, '
                    '"previsibilite": n}')
                res, exclue = {}, False
                try:
                    r = ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=300, allowed_tries=2).invoke(consigne))
                    res = {"p_I": borner(float(r["p"])), "raison": str(r.get("raison", ""))[:300],
                           "notes": {d: r.get(d) for d in DIMENSIONS}, "C": confiance(r)}
                    exclue = bool(r.get("connait_issue"))
                except Exception as e:
                    res = {"erreur": f"{type(e).__name__}: {e}"[:200]}
                cout = float(cm.current_usage or 0)
            ligne = {"type": "banc_jackisch", "jeu": j, "question_id": x["qid"], "famille": fam,
                     "version_bot": ap.VERSION_BOT, "titre": x["titre"][:500], "issue": x["issue"],
                     "p_B": float(vue["frequence"]), **res, "exclue": exclue, "modele": MODELE,
                     "cout_usd": round(cout, 4), "licence": "ForecastBench, Forecasting Research Institute, CC BY-SA 4.0"}
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            f.flush()
            deja.add(x["qid"])
            cumul += cout
            pire = max(pire, cout)
            if res.get("p_I") is not None and res.get("C") is not None:
                faites += 1
            print(f"{fam} {x['qid'][:45]} : I {res.get('p_I')} · C {res.get('C')} · B {vue['frequence']:.3f} · "
                  f"issue {x['issue']} · {cout:.4f} $", flush=True)
    print(f"{faites} question(s) ; coût {cumul:.2f} $ (plafond {budget:.2f} $).")
    resumer()
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("rapide", "neuf", "resumer"))
    a.add_argument("--n", type=int, default=300)
    a.add_argument("--budget", type=float, default=None)
    o = a.parse_args()
    if o.mode == "resumer":
        resumer(); sys.exit(0)
    b = o.budget if o.budget is not None else (0.5 if o.mode == "rapide" else 3.0)
    sys.exit(asyncio.run(rapide(b) if o.mode == "rapide" else neuf(o.n, b)))
