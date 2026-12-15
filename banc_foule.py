"""Foule de modèles et extrémisation (preenregistrements/foule-extremisation.md, validé par l'auteur le 2026-12-15 à
11 h 42). Chaque jour, jusqu'à 20 nouvelles questions oui/non de Manifold : Qwen (Q) et Gemma (G), modèles locaux,
même consigne que le bras A du banc des dossiers ; M = moyenne ; E = logit⁻¹(1,3 × logit(M)). Scellé le jour même.
Verdicts à 250 questions résolues, un seul passage, après des contrôles d'intégrité fixés d'avance.

    uv run python banc_foule.py            # prévisions du jour + relevé des issues
    uv run python banc_foule.py mesure     # contrôles, mesures, verdicts (un seul passage chacun)
Fichiers publics : registre/banc-foule/ (titres de questions publiques et nos probabilités ; jamais les cotes).
"""
from __future__ import annotations

import contextlib
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import banc_dossiers as bd
import questions_externes as qe

DOSSIER = Path("registre/banc-foule")
PREV, RES = DOSSIER / "previsions.jsonl", DOSSIER / "resolutions.jsonl"
DEBUT, MAX_PAR_JOUR, FRAICHEUR, MAX_ISSUES = "2026-12-15", 20, 3, 80
FACTEUR, N_VERDICT, GRAINE, ECHECS_MAX = 1.3, 250, 20261215, 0.20


def borne(p: float) -> float:
    return min(0.99, max(0.01, p))


def extremiser(p: float, a: float = FACTEUR) -> float:
    p = borne(p)
    return borne(1 / (1 + math.exp(-a * math.log(p / (1 - p)))))


def brut(d: dict | None) -> float | None:
    """Probabilité telle que le modèle l'a donnée (sans bornes) ; None si illisible."""
    try:
        p = float((d or {}).get("probabilite"))
    except (TypeError, ValueError):
        return None
    return p if 0 <= p <= 1 else None


def encore_ouvertes(C: list[dict], client=None) -> list[dict]:
    """Écarte, juste avant de sceller, les questions déjà résolues (seul l'état est lu, jamais les cotes)."""
    import httpx

    import politesse
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
    try:
        out = []
        for q in C:
            try:
                if not qe.obtenir(client, bd.MARCHE + q["id"], {}).get("isResolved"):
                    out.append(q)
            except Exception:
                continue                                # état inconnu : pas scellée aujourd'hui
        return out
    finally:
        if own:
            client.close()


def candidates(externes: list[dict], deja: set[str], auj: date) -> list[dict]:
    debut = max(DEBUT, (auj - timedelta(days=FRAICHEUR)).isoformat())
    out = [q for q in externes if q.get("plateforme") == "manifold" and q.get("categorie") == "BINARY"
           and q["id"] not in deja and debut <= q.get("cree", "") <= auj.isoformat() and not qe.bruit(q["titre"])
           and (q.get("cloture") or "9999") > auj.isoformat()]              # pas une question qui ferme aujourd'hui
    return out[:MAX_PAR_JOUR]


def prevoir(auj: date, demander_q=None, demander_g=None, ouvertes=None) -> dict:
    deja = {x["id"] for x in bd._jsonl(PREV)}
    C = (ouvertes or encore_ouvertes)(candidates(qe.lire(), deja, auj))
    if not C:
        return {"candidates": 0, "scellees": 0}
    DOSSIER.mkdir(parents=True, exist_ok=True)
    rep: dict[str, dict] = {q["id"]: {} for q in C}
    erreurs = []
    for nom, cle, dem in (("ecrivain", "Q", demander_q), ("relecteur", "G", demander_g)):
        serveur, cpt = contextlib.nullcontext(), None
        if dem is None:
            import modeles_locaux as ml
            import questions_possibles as qp
            dem, cpt = qp.demander_local(nom)
            serveur = ml.Serveur(nom)
        try:
            with serveur:
                for q in C:
                    try:
                        rep[q["id"]][cle] = brut(dem(bd.consigne(q, auj), cpt))
                    except Exception:
                        rep[q["id"]][cle] = None
        except Exception as e:
            erreurs.append(f"{nom} : {type(e).__name__} {e}"[:160])
    if erreurs:                                     # panne d'un modèle (pas une réponse illisible) : rien n'est scellé,
        return {"candidates": len(C), "scellees": 0, "erreurs": erreurs}   # les questions restent candidates 3 jours
    n = 0
    maintenant = datetime.now(timezone.utc)
    with PREV.open("a", encoding="utf-8", buffering=1) as f:
        for q in C:
            qb, gb = rep[q["id"]].get("Q"), rep[q["id"]].get("G")
            ligne = {"id": q["id"], "titre": q["titre"], "cree": q["cree"], "cloture": q.get("cloture"),
                     "scelle": auj.isoformat(), "scelle_ms": int(maintenant.timestamp() * 1000),
                     "Q_brut": qb, "G_brut": gb}
            if qb is None or gb is None:
                ligne["echec"] = True                   # préenregistré : écrit, compté, hors calcul
            else:
                Q, G = borne(qb), borne(gb)
                ligne |= {"Q": Q, "G": G}
                M = borne((Q + G) / 2)
                ligne |= {"M": round(M, 4), "E": round(extremiser(M), 4)}
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            n += 1
    return {"candidates": len(C), "scellees": n, **({"erreurs": erreurs} if erreurs else {})}


def relever(auj: date, client=None) -> dict:
    import httpx

    import politesse
    faites = {x["id"] for x in bd._jsonl(RES)}
    f_essais = DOSSIER / "essais.json"                  # dernier essai par question : les moins récemment essayées d'abord
    essais = json.loads(f_essais.read_text(encoding="utf-8")) if f_essais.exists() else {}
    a_voir = [x for x in bd._jsonl(PREV) if x["id"] not in faites and not x.get("echec")
              and (x.get("cloture") or "9999") <= auj.isoformat()]
    a_voir.sort(key=lambda x: essais.get(x["id"], ""))
    n, own = 0, client is None
    client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
    try:
        DOSSIER.mkdir(parents=True, exist_ok=True)
        with RES.open("a", encoding="utf-8") as f:
            for x in a_voir[:MAX_ISSUES]:
                essais[x["id"]] = auj.isoformat()
                try:
                    m = qe.obtenir(client, bd.MARCHE + x["id"], {})
                except Exception:
                    continue
                v = bd.issue(m)
                if v is None and not m.get("isResolved"):
                    continue
                quand = m.get("resolutionTime") or m.get("closeTime")
                f.write(json.dumps({"id": x["id"], "issue": v, "releve": auj.isoformat(),
                                    "resolution_ms": int(quand) if isinstance(quand, (int, float)) else None}) + "\n")
                n += 1
    finally:
        f_essais.write_text(json.dumps(essais), encoding="utf-8")
        if own:
            client.close()
    return {"a_voir": len(a_voir), "relevees": n}


def controles(prev: list[dict], res: list[dict]) -> dict:
    """Contrôles d'intégrité fixés dans le préenregistrement, passés avant tout verdict."""
    ids = [x["id"] for x in prev]
    r = {x["id"]: x for x in res}
    sans_date = sum(1 for x in prev if x["id"] in r and r[x["id"]].get("resolution_ms") is None)
    avant = sans_date == 0 and all(r[x["id"]]["resolution_ms"] > x.get("scelle_ms", 0) for x in prev if x["id"] in r)
    echecs = sum(1 for x in prev if x.get("echec")) / len(prev) if prev else 0.0
    autres = sum(1 for x in res if x.get("issue") not in (0, 1))
    c = {"1_prevision_avant_resolution": avant, "2_aucun_doublon": len(ids) == len(set(ids)),
         "3_echecs_sous_20pc": echecs < ECHECS_MAX, "part_echecs": round(echecs, 3),
         "4_issues_autres_comptees": autres, "resolutions_sans_date": sans_date}
    c["valides"] = c["1_prevision_avant_resolution"] and c["2_aucun_doublon"] and c["3_echecs_sous_20pc"]
    return c


def mesurer(prev: list[dict], res: list[dict], deja_rendu: bool = False) -> dict:
    issues = {x["id"]: x["issue"] for x in res if x.get("issue") in (0, 1)}
    P = [x for x in prev if not x.get("echec") and x["id"] in issues]
    ok = [x for x in prev if not x.get("echec")]
    out: dict = {"scellees": len(prev), "resolues": len(P), "controles": controles(prev, res)}
    # mesure 2 : arrondi (dès les premières prévisions)
    for cle in ("Q", "G"):
        v = [x.get(f"{cle}_brut", x.get(cle)) for x in ok]
        if v:
            out[f"arrondi_{cle}"] = {"n": len(v), "multiple_005": round(sum(abs(p * 20 - round(p * 20)) < 1e-6 for p in v) / len(v), 3),
                                     "multiple_01": round(sum(abs(p * 10 - round(p * 10)) < 1e-6 for p in v) / len(v), 3)}
    y = [issues[x["id"]] for x in P]
    # mesure 1 : penchant vers le « oui » (dès 50 résolues)
    if len(P) >= 50:
        for cle in ("Q", "G"):
            m, lo, hi = bd._intervalle([x[cle] - issues[x["id"]] for x in P], GRAINE)
            out[f"penchant_oui_{cle}"] = {"n": len(P), "ecart": round(m, 4), "intervalle_95": [round(lo, 4), round(hi, 4)]}
    def br(cle):
        return [(x[cle] - issues[x["id"]]) ** 2 for x in P]
    if deja_rendu:
        out["verdict"] = "déjà rendu (voir verdicts_rendus) : plus recalculé"
    elif len(P) >= N_VERDICT and out["controles"]["valides"]:
        for nom, a, b in (("test_3_foule", "M", "Q"), ("test_4_extremisation", "E", "M")):
            e = [u - v for u, v in zip(br(a), br(b))]
            m, lo, hi = bd._intervalle(e, GRAINE)
            out[nom] = {"n": len(P), f"ecart_brier_{a}_moins_{b}": round(m, 4), "intervalle_95": [round(lo, 4), round(hi, 4)],
                        "gagne": hi < 0}
        out["rapporte_G"] = {"brier_G": round(sum(br("G")) / len(P), 4), "brier_Q": round(sum(br("Q")) / len(P), 4),
                             "ecart_G_moins_Q": round((sum(br("G")) - sum(br("Q"))) / len(P), 4),
                             "questions": sorted(x["id"] for x in P)}
    elif len(P) >= N_VERDICT:
        out["invalide"] = "un contrôle d'intégrité a échoué : pas de verdict"
    else:
        out["il_faut"] = N_VERDICT
    return out


def principal(argv: list[str]) -> int:
    auj = datetime.now(timezone.utc).date()
    if argv[1:2] == ["mesure"]:
        f = DOSSIER / "mesure.json"
        garde = (json.loads(f.read_text(encoding="utf-8")).get("verdicts_rendus") or {}) if f.exists() else {}
        r = mesurer(bd._jsonl(PREV), bd._jsonl(RES), deja_rendu=bool(garde))
        if not garde and any(k in r for k in ("test_3_foule", "invalide")):      # un seul passage, figé d'un bloc
            garde = {k: r.pop(k) for k in ("test_3_foule", "test_4_extremisation", "rapporte_G", "invalide") if k in r}
            garde |= {"controles": r["controles"], "rendu_le": auj.isoformat()}
        DOSSIER.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({**r, "verdicts_rendus": garde}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in r.items() if k != "controles"}, ensure_ascii=False))
        return 0
    p = prevoir(auj)
    print(json.dumps({"jour": auj.isoformat(), **p, **relever(auj)}, ensure_ascii=False))
    return 1 if p.get("erreurs") else 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
