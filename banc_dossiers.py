"""Banc des dossiers prêts et des taux de base (preenregistrements/dossiers-possibles.md, validé par l'auteur le
2026-12-13 à 16 h 43). Hors Metaculus : questions oui/non de Manifold.

Chaque jour : les questions oui/non de Manifold créées depuis le 2026-12-14 (dans les 3 derniers jours) qui
correspondent à un dossier écrit AVANT leur création ; au plus 15 par jour. Trois prévisions scellées :
A = le modèle local du serveur (Qwen3 4B, amendement du 2026-12-13, tout local) avec titre et échéance ; B = la même chose plus nos dossiers ; C = taux de base mécanique quand le
titre porte un seuil chiffré dans l'échelle de la série. Puis relevé des issues (oui / non seulement ; jamais la cote).
Écrit registre/banc-dossiers/previsions.jsonl et resolutions.jsonl (publics : titres de questions publiques, nos
probabilités, l'issue ; aucun titre d'article, aucune cote).
    uv run python banc_dossiers.py           # passage du jour (prévisions puis issues)
    uv run python banc_dossiers.py mesure    # verdicts préenregistrés (quand les conditions sont réunies)
"""
from __future__ import annotations

import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import dossiers_possibles as dp
import questions_externes as qe

DOSSIER = Path("registre") / "banc-dossiers"
PREV, RES = DOSSIER / "previsions.jsonl", DOSSIER / "resolutions.jsonl"
DEBUT, MAX_PAR_JOUR, FRAICHEUR, MAX_ISSUES = "2026-12-14", 15, 3, 60
MARCHE = "https://api.manifold.markets/v0/market/"
# 2026-12-15 (amendement validé par l'auteur, 11 h 08, avant toute prévision) : verdict 1 à 250 questions, B gagne si la
# borne haute est sous 0 (environ 84 % de chances de voir un vrai gain de 0,03 ; 100 questions n'en voyaient que 7 à 27 %)
N_B, N_C, ECART_C, TIRAGES, GRAINE = 250, 50, 0.02, 2000, 20261213


def _jsonl(f: Path) -> list[dict]:
    """Lignes lisibles seulement (une ligne tronquée par un arrêt brutal ne bloque pas le banc)."""
    out = []
    for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def candidates(externes: list[dict], deja: set[str], D: dict | None, auj: date) -> list[tuple[dict, list[dict]]]:
    debut = max(DEBUT, (auj - timedelta(days=FRAICHEUR)).isoformat())
    out, etats = [], {}
    for q in externes:
        if q.get("plateforme") != "manifold" or q.get("categorie") != "BINARY" or q["id"] in deja:
            continue
        if not (debut <= q.get("cree", "") <= auj.isoformat()) or qe.bruit(q["titre"]):
            continue
        # 2026-12-15 : dossiers tels qu'ils étaient AVANT le jour de création de la question (archive datée) ; `D`
        # (état courant) ne sert plus que si aucune archive n'est fournie (tests)
        if D is None:
            if q["cree"] not in etats:
                etats[q["cree"]] = dp.etat_avant(q["cree"])
            Dq = etats[q["cree"]]
        else:
            Dq = D
        T = dp.trouver(q["titre"], Dq, avant=q["cree"])
        if T:
            out.append((q, T))
    return out[:MAX_PAR_JOUR]


def consigne(q: dict, auj: date, dossiers: list[dict] | None = None) -> list[dict]:
    t = (f"Forecasting question (yes/no): {q['titre']}\nQuestion closes: {q.get('cloture') or 'not stated'}\n"
         f"Today: {auj.isoformat()}\n")
    if dossiers:
        t += ("\nPrepared files from our internal sources (written before the question existed; they may be "
              "irrelevant):\n" + "\n".join(dp.texte(d) for d in dossiers) + "\n")
    t += ('\nGive your probability that the question resolves YES. Answer in JSON only: '
          '{"probabilite": number between 0 and 1}')
    return [{"role": "system", "content": "You are a careful forecaster. You never use betting odds or crowd forecasts."},
            {"role": "user", "content": t}]


def lire_probabilite(d: dict | None) -> float | None:
    try:
        p = float((d or {}).get("probabilite"))
    except (TypeError, ValueError):
        return None
    return min(0.99, max(0.01, p)) if 0 <= p <= 1 else None


def bras_c(q: dict, dossiers: list[dict], auj: date, lire=None) -> dict | None:
    s = dp.seuil_du_titre(q["titre"])
    if not s:
        return None
    seuil, sens = s
    if lire is None:
        import adaptateurs as ad
        lire = ad.lire
    fin = q.get("cloture")
    horizon = (date.fromisoformat(fin) - auj).days if fin and fin > auj.isoformat() else 30
    for d in dossiers:
        if not dp.plausible(seuil, d.get("serie")):
            continue
        try:
            r = dp.taux_de_base(lire(d["serie"]["adaptateur"]), seuil, sens, horizon, auj)
        except Exception:
            r = None
        if r:
            return {**r, "seuil": seuil, "sens": sens, "serie": d["serie"]["adaptateur"]}
    return None


def prevoir(auj: date, demander=None, compteur=None, lire=None) -> dict:
    import contextlib

    import questions_possibles as qp
    deja = {x["id"] for x in _jsonl(PREV)}
    C = candidates(qe.lire(), deja, None, auj)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    n = 0
    serveur = contextlib.nullcontext()
    if demander is None:
        import modeles_locaux as ml
        demander, compteur = qp.demander_local("ecrivain")
        serveur = ml.Serveur("ecrivain") if C else contextlib.nullcontext()
    try:
        with serveur, PREV.open("a", encoding="utf-8", buffering=1) as f:     # une ligne écrite = une ligne sur disque
            for q, T in C:
                a = lire_probabilite(demander(consigne(q, auj), compteur))
                b = lire_probabilite(demander(consigne(q, auj, T), compteur))
                if a is None or b is None:
                    continue                            # pas scellée : réessayée tant que la question a moins de 3 jours
                c = bras_c(q, T, auj, lire)
                f.write(json.dumps({"id": q["id"], "titre": q["titre"], "cree": q["cree"], "cloture": q.get("cloture"),
                                    "scelle": auj.isoformat(), "A": a, "B": b, "C": c["probabilite"] if c else None,
                                    "C_detail": c, "dossiers": [d["id"] for d in T]}, ensure_ascii=False) + "\n")
                n += 1
    except Exception as e:                          # modèle local absent : le relevé des issues et la mesure tournent quand même
        return {"candidates": len(C), "scellees": n, "erreur": f"{type(e).__name__} {e}"[:200]}
    return {"candidates": len(C), "scellees": n, "appels": getattr(compteur, "appels", None)}


def issue(marche: dict) -> int | None:
    """1 / 0 si la question est résolue OUI / NON ; None sinon (annulée, partielle, ouverte). Rien d'autre n'est lu."""
    if not marche.get("isResolved"):
        return None
    return {"YES": 1, "NO": 0}.get(str(marche.get("resolution") or "").upper())


def relever(auj: date, client=None) -> dict:
    import httpx

    import politesse
    faites = {x["id"] for x in _jsonl(RES)}
    a_voir = [x for x in _jsonl(PREV) if x["id"] not in faites and (x.get("cloture") or "9999") <= auj.isoformat()]
    n = 0
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
    try:
        with RES.open("a", encoding="utf-8") as f:
            for x in a_voir[:MAX_ISSUES]:
                try:
                    m = qe.obtenir(client, MARCHE + x["id"], {})
                except Exception:
                    continue
                v = issue(m)
                if v is None and not m.get("isResolved"):
                    continue
                f.write(json.dumps({"id": x["id"], "issue": v, "releve": auj.isoformat()}) + "\n")
                n += 1
    finally:
        if own:
            client.close()
    return {"a_voir": len(a_voir), "relevees": n}


def _intervalle(e: list[float], graine: int = GRAINE, tirages: int = TIRAGES) -> tuple[float, float, float]:
    rng = random.Random(graine)
    n = len(e)
    b = sorted(sum(e[rng.randrange(n)] for _ in range(n)) / n for _ in range(tirages))
    return sum(e) / n, b[int(0.025 * tirages)], b[int(0.975 * tirages) - 1]


def mesurer(prev: list[dict], res: list[dict]) -> dict:
    issues = {r["id"]: r["issue"] for r in res if r.get("issue") in (0, 1)}
    P = [x for x in prev if x["id"] in issues]
    out = {"resolues": len(P)}
    if len(P) >= N_B:
        e = [(x["B"] - issues[x["id"]]) ** 2 - (x["A"] - issues[x["id"]]) ** 2 for x in P]
        m, lo, hi = _intervalle(e)
        out["verdict_1"] = {"n": len(P), "ecart_brier_B_moins_A": round(m, 4), "intervalle_95": [round(lo, 4), round(hi, 4)],
                            "B_gagne": hi < 0}
    else:
        out["verdict_1"] = {"pret": False, "n": len(P), "il_faut": N_B}
    PC = [x for x in P if x.get("C") is not None]
    if len(PC) >= N_C:
        e = [(x["C"] - issues[x["id"]]) ** 2 - 0.25 for x in PC]
        m, lo, hi = _intervalle(e)
        ea = [(x["C"] - issues[x["id"]]) ** 2 - (x["A"] - issues[x["id"]]) ** 2 for x in PC]
        out["verdict_2"] = {"n": len(PC), "ecart_brier_C_moins_50": round(m, 4), "intervalle_95": [round(lo, 4), round(hi, 4)],
                            "C_gagne": m <= -ECART_C and hi < 0, "ecart_C_moins_A_rapporte": round(sum(ea) / len(ea), 4)}
    else:
        out["verdict_2"] = {"pret": False, "n": len(PC), "il_faut": N_C}
    return out


def principal(argv: list[str]) -> int:
    auj = datetime.now(timezone.utc).date()
    if argv[1:2] == ["mesure"]:
        r = mesurer(_jsonl(PREV), _jsonl(RES))
        f = DOSSIER / "mesure.json"
        garde = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        for k in ("verdict_1", "verdict_2"):              # un seul passage : un verdict rendu n'est jamais recalculé
            if k not in garde and r[k].get("pret", True):
                garde[k] = {**r[k], "rendu_le": auj.isoformat()}
        if garde:
            f.write_text(json.dumps(garde, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({"calcul": r, "verdicts_rendus": garde}, ensure_ascii=False))
        return 0
    r = {"jour": auj.isoformat(), **prevoir(auj), **relever(auj)}
    print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
