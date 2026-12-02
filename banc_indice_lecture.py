"""L'indice mécanique aide-t-il le modèle à lire la question ? (preenregistrements/indice-lecture.md, 2026-12-02)

    python banc_indice_lecture.py lire --budget 2   # deux lectures par question (avec et sans indice), gpt-5-mini
    python banc_indice_lecture.py noter             # un seul passage ; registre/banc-indice-lecture.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
from datetime import date, datetime, timezone
from pathlib import Path

R = Path("registre")
ECH = R / "reprise2-lecture-echantillon.json"
CTRL = R / "reprise2-lecture-controleur.json"
INDICES = R / "indices-lecture.json"
LECTURES = R / "banc-indice-lecture.jsonl"
SORTIE = R / "banc-indice-lecture.json"
MODELE = "azure_ai/gpt-5-mini"
GRAINE = 20261205

CONV_SEUIL = """Rends UNIQUEMENT un objet JSON {"seuil": nombre ou null, "sens": "au-dessus" | "au-dessous" | "egal_ou_intervalle" | null, "unite": "pourcentage" | "monnaie" | "points_de_base" | "nombre" | null}.
- seuil : le nombre qui décide l'issue (100000 pour « Bitcoin above $100,000 » ; 1.5e12 pour « 1.5 trillion » ; 4 pour « 4% »). Pas une année, une date, un nom de produit, un numéro d'édition ou de loi. null s'il n'y a pas de tel nombre écrit.
- sens : de quel côté du seuil la réponse est OUI ; null s'il n'y a pas de seuil.
Conventions : « no change », « no rate cuts », « any X » ou « at least one » sans autre nombre → null partout. Deux nombres : celui qui décide l'issue finale ; une condition (« if >100 detonations, will yields decline by 3%? ») n'est pas l'issue (→ 3) ; valeur + durée (« VIX above 30 on more than 5 days ») → la durée (5) ; deux nombres joints par « or » → le dernier ; un nombre qui ne fixe que le périmètre (« a city of over 1 million ») n'est pas un seuil. Prix d'actif sans signe → monnaie. « by 25 bps » sans « + » → egal_ou_intervalle. « drop by 30% », « halved » → 30 (ou 50), au-dessus, pourcentage. « top N », « first N » → N, au-dessous, nombre. « more than half » → 50, au-dessus, pourcentage. « between A and B » → A, egal_ou_intervalle. Un seuil écrit en chiffres seulement dans les critères compte."""
CONV_DATE = """Rends UNIQUEMENT un objet JSON {"echeance": "AAAA-MM-JJ" ou null} : le DERNIER JOUR où l'événement peut se produire et compter pour OUI.
Conventions : une date des critères prime sur le titre ; « before January 1, AAAA » ou « before AAAA » → 31 décembre AAAA−1 ; « by AAAA », « in AAAA », « by the end of AAAA » → 31 décembre AAAA ; « by DATE » → DATE ; « before DATE » → la veille ; « until at least DATE » → DATE ; un mois → son dernier jour ; « before March 2027 » → dernier jour de février ; « mid-AAAA » → 30 juin ; « early AAAA » → 31 mars ; « late AAAA » → 31 décembre ; année d'un événement sans date écrite → 31 décembre ; question conditionnelle → l'échéance du déclencheur écrite, sauf date finale écrite ; série mensuelle → dernier jour du mois mesuré ; ignore les délais de publication, de vérification ou d'annulation ; null s'il n'y a aucune échéance écrite. N'ajoute jamais une date connue de mémoire."""


def _texte(x: dict) -> str:
    crit = ((x.get("resolution_criteria") or "") + "\n" + (x.get("fine_print") or ""))[:1800]
    return f"QUESTION : {x['question']}\nCRITÈRES : {crit}\nCONTEXTE : {(x.get('background') or '')[:600]}"


def _indice(champ: str, i: dict | None) -> str:
    if not i:
        return ""
    if champ == "seuil":
        return (f"\nLecture mécanique (peut être fausse ; à vérifier dans le texte) : seuil probable {i['seuil']:g}, "
                f"sens {i['sens']}, unité {i['unite']}.")
    return f"\nLecture mécanique (peut être fausse ; à vérifier dans le texte) : échéance probable {i['echeance']}."


async def lire(budget: float) -> int:
    import alphabet_modeles as am
    import alphabet_pipeline as ap
    from forecasting_tools import MonetaryCostManager
    E = json.loads(ECH.read_text(encoding="utf-8"))
    I = json.loads(INDICES.read_text(encoding="utf-8"))
    faits = set()
    if LECTURES.exists():
        faits = {(json.loads(l)["champ"], json.loads(l)["id"], json.loads(l)["avec_indice"])
                 for l in LECTURES.read_text(encoding="utf-8").splitlines() if l.strip()}
    h = random.Random(GRAINE)
    taches = []
    for champ, conv in (("seuil", CONV_SEUIL), ("date_limite", CONV_DATE)):
        for x in E[champ]:
            ordre = [False, True]
            h.shuffle(ordre)
            taches += [(champ, conv, x, avec) for avec in ordre if (champ, x["id"], avec) not in faits]
    etat = {"cumul": 0.0}
    sem, verrou = asyncio.Semaphore(8), asyncio.Lock()       # 8 appels en parallèle : ~1 000 lectures en moins d'une heure

    async def une(champ, conv, x, avec, f):
        async with sem:
            if etat["cumul"] >= budget:
                return
            ind = I[champ].get(x["id"]) if avec else None
            with MonetaryCostManager() as cm:
                try:
                    r = ap.extraire_json(await am.llm(MODELE, temperature=0.2, timeout=120, allowed_tries=2)
                                         .invoke(conv + "\n\n" + _texte(x) + _indice(champ, ind)))
                except Exception as e:
                    r = {"erreur": type(e).__name__}
                cout = float(cm.current_usage or 0)
            async with verrou:
                etat["cumul"] += cout
                f.write(json.dumps({"champ": champ, "id": x["id"], "avec_indice": avec, "indice": ind,
                                    "lecture": r, "cout_usd": round(cout, 5)}, ensure_ascii=False) + "\n")
                f.flush()

    with LECTURES.open("a", encoding="utf-8") as f:
        await asyncio.gather(*(une(c, cv, x, a, f) for c, cv, x, a in taches))
    print(f"{len(taches)} lectures demandées ; coût {etat['cumul']:.2f} $")
    return 0


def _juste(champ: str, lu, vrai) -> bool:
    if vrai is None:
        return lu is None
    if lu is None:
        return False
    try:
        if champ == "seuil":
            return abs(float(lu) - float(vrai)) <= 0.005 * max(abs(float(vrai)), 1e-9)
        if champ == "date_limite":
            return abs((date.fromisoformat(str(lu)[:10]) - date.fromisoformat(vrai)).days) <= 1
    except (TypeError, ValueError):
        return False
    return str(lu) == str(vrai)


def noter() -> int:
    C = json.loads(CTRL.read_text(encoding="utf-8"))
    vrai = {"seuil": {c["id"]: c for c in C["seuil"]}, "date_limite": {c["id"]: {"echeance": c.get("echeance")}
                                                                       for c in C["date_limite"]}}
    L = {}
    for l in LECTURES.read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            L[(x["champ"], x["id"], x["avec_indice"])] = x
    res = {}
    for champ, sous in (("seuil", ("seuil", "sens", "unite")), ("date_limite", ("echeance",))):
        for k in sous:
            paires, indice_faux = [], []
            for i, v in vrai[champ].items():
                a, b = L.get((champ, i, True)), L.get((champ, i, False))
                if not a or not b or "erreur" in a["lecture"] or "erreur" in b["lecture"]:
                    continue
                ja, jb = _juste(k if champ == "seuil" else "date_limite", a["lecture"].get(k), v.get(k)), \
                    _juste(k if champ == "seuil" else "date_limite", b["lecture"].get(k), v.get(k))
                paires.append((ja, jb))
                ind = a.get("indice")
                if ind is not None and not _juste(k if champ == "seuil" else "date_limite", ind.get(k), v.get(k)):
                    indice_faux.append((ja, jb))
            d = [int(x) - int(y) for x, y in paires]
            h = random.Random(GRAINE)
            boot = sorted(sum(h.choice(d) for _ in d) / len(d) for _ in range(2000)) if d else [0]
            ea, eb = (sum(x for x, _ in paires) / len(paires), sum(y for _, y in paires) / len(paires)) if paires else (None, None)
            fa = sum(x for x, _ in indice_faux) / len(indice_faux) if indice_faux else None
            fb = sum(y for _, y in indice_faux) / len(indice_faux) if indice_faux else None
            aide = bool(d and ea > eb and boot[49] > 0)
            garde = fa is None or fa >= fb - 0.05
            res[k] = {"n": len(paires), "exactitude_avec": round(ea, 4) if ea is not None else None,
                      "exactitude_sans": round(eb, 4) if eb is not None else None,
                      "ecart": round(sum(d) / len(d), 4) if d else None, "ic95": [round(boot[49], 4), round(boot[1949], 4)],
                      "indice_faux_n": len(indice_faux), "indice_faux_avec": round(fa, 4) if fa is not None else None,
                      "indice_faux_sans": round(fb, 4) if fb is not None else None, "aide": aide, "garde_fou": garde,
                      "atteint": aide and garde}
    cout = sum(x.get("cout_usd", 0) for x in L.values())
    out = {"champs": res, "meta": {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                   "lectures": len(L), "cout_usd": round(cout, 3)}}
    SORTIE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("mode", choices=("lire", "noter"))
    a.add_argument("--budget", type=float, default=2.0)
    o = a.parse_args()
    raise SystemExit(asyncio.run(lire(o.budget)) if o.mode == "lire" else noter())
