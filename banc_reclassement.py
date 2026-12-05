"""Reclassement des résultats de la page de recherche par les notes de l'auteur (2026-12-05).

Applique preenregistrements/reclassement-notes.md tel quel (accord de l'auteur, 22 h 49), un seul passage, sur le
serveur. N'écrit que des CHIFFRES dans registre/banc-reclassement.json (aucune recherche, aucun titre, aucun lien).
    uv run --with scikit-learn==1.5.2 python banc_reclassement.py
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

import recherche_index as ri

JUGEMENTS = ri.INDEX.parent / "jugements.jsonl"
SORTIE = Path("registre/banc-reclassement.json")
GRAINE, TIRAGES, PART_APPRENTISSAGE = 20261205, 5000, 0.70
A_PRIORI, POIDS = 0.35, 5
INDICES = ["bm25", "champ_titre", "champ_traduction", "champ_mots", "source", "anciennete", "longueur",
           "traduite", "brief", "sens"]


def _jour(t: str) -> date | None:
    try:
        return date.fromisoformat(str(t)[:10])
    except ValueError:
        return None


def charger(c, jugements: Path) -> tuple[list[dict], dict]:
    notes: dict[tuple[str, str], dict] = {}
    for l in jugements.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(l)
        except ValueError:
            continue
        k = (ri.norme(d.get("q") or ""), d.get("lien"))
        if d.get("note") in (0, 1) and k[0]:
            notes[k] = d
        elif d.get("note") == -1:
            notes.pop(k, None)
    lignes, absents = [], 0
    for (q, lien), d in notes.items():
        r = c.execute("SELECT rowid, titre, COALESCE(titre_fr, ''), COALESCE(mots, ''), source, genre, date FROM docs "
                      "WHERE lien = ?", (lien,)).fetchone()
        if not r:
            absents += 1
            continue
        lignes.append({"q": q, "q_brute": d.get("q") or q, "note": int(d["note"]), "rowid": r[0], "titre": r[1],
                       "titre_fr": r[2], "mots": r[3], "source": r[4] or "", "genre": r[5] or "", "date_doc": r[6] or "",
                       "date_note": d.get("date") or "", "rang": d.get("rang"), "origine": d.get("origine") or "libre"})
    return lignes, {"notes": len(notes), "absentes_de_l_index": absents, "retenues": len(lignes)}


def bm25(c, q: str, rowid: int) -> float:
    mots = [m for m in q.split() if len(m) > 1][:12]
    if not mots:
        return 0.0
    expr = "{titre mots titre_fr} : (" + " ".join(f'"{m}"' for m in mots) + ")"
    r = c.execute("SELECT bm25(docs_fts) FROM docs_fts WHERE docs_fts MATCH ? AND rowid = ?", (expr, rowid)).fetchone()
    return float(-r[0]) if r else 0.0


def decouper(lignes: list[dict]) -> tuple[set, set]:
    qs = sorted({x["q"] for x in lignes})
    rng = np.random.default_rng(GRAINE)
    rng.shuffle(qs)
    k = int(round(len(qs) * PART_APPRENTISSAGE))
    return set(qs[:k]), set(qs[k:])


def indices(c, lignes: list[dict], appr: set, plongeur) -> np.ndarray:
    st: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for x in lignes:
        if x["q"] in appr:
            st[x["source"]][0] += x["note"]
            st[x["source"]][1] += 1
    # proximité de sens : cosinus recherche / titre (et traduction), le meilleur des deux
    textes = sorted({x["q_brute"] for x in lignes} | {x["titre"] for x in lignes} | {x["titre_fr"] for x in lignes if x["titre_fr"]})
    vec = {t: np.asarray(v, dtype=float) for t, v in zip(textes, plongeur(textes))}

    def cos(a, b):
        va, vb = vec[a], vec[b]
        return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-12))
    X = []
    for x in lignes:
        champ = ri.champ(x["q"].split(), x["titre"], x["titre_fr"], x["mots"])
        o, n = st.get(x["source"], [0, 0])
        dn, dd = _jour(x["date_note"]), _jour(x["date_doc"])
        anc = min(60, max(0, (dn - dd).days)) if dn and dd else 30
        sens = max([cos(x["q_brute"], x["titre"])] + ([cos(x["q_brute"], x["titre_fr"])] if x["titre_fr"] else []))
        X.append([bm25(c, x["q"], x["rowid"]), champ == "titre", champ == "traduction", champ == "mots",
                  (o + A_PRIORI * POIDS) / (n + POIDS), anc, len(x["titre"].split()), bool(x["titre_fr"]),
                  x["genre"] == "brief", sens])
    return np.asarray(X, dtype=float)


def auc_par_recherche(lignes, scores, garder) -> dict[str, float]:
    from sklearn.metrics import roc_auc_score
    par_q: dict[str, list[int]] = defaultdict(list)
    for i, x in enumerate(lignes):
        if garder(i):
            par_q[x["q"]].append(i)
    out = {}
    for q, ii in par_q.items():
        y = [lignes[i]["note"] for i in ii]
        if 0 < sum(y) < len(y):
            out[q] = float(roc_auc_score(y, [scores[i] for i in ii]))
    return out


def ecart(a: dict, b: dict) -> dict:
    qs = sorted(set(a) & set(b))
    if not qs:
        return {"recherches": 0}
    d = np.array([a[q] - b[q] for q in qs])
    rng = np.random.default_rng(GRAINE)
    m = d[rng.integers(0, len(d), size=(TIRAGES, len(d)))].mean(axis=1)
    return {"recherches": len(qs), "ecart": round(float(d.mean()), 4),
            "intervalle_90": [round(float(np.quantile(m, 0.05)), 4), round(float(np.quantile(m, 0.95)), 4)]}


def calculer(c, jugements: Path, plongeur) -> dict:
    from sklearn.linear_model import LogisticRegression
    lignes, compte = charger(c, jugements)
    appr, test = decouper(lignes)
    X = indices(c, lignes, appr, plongeur)
    y = np.array([x["note"] for x in lignes])
    ia = np.array([x["q"] in appr for x in lignes])
    mu, sd = X[ia].mean(axis=0), X[ia].std(axis=0) + 1e-9
    Z = (X - mu) / sd
    mod = LogisticRegression(C=1.0, max_iter=2000).fit(Z[ia], y[ia])
    s_mod = mod.decision_function(Z)
    s_date = np.array([(_jour(x["date_doc"]) or date(2000, 1, 1)).toordinal() for x in lignes], dtype=float)
    s_bm25, s_sens = X[:, 0], X[:, INDICES.index("sens")]
    dans_test = lambda i: lignes[i]["q"] in test                                     # noqa: E731
    A = {nom: auc_par_recherche(lignes, s, dans_test) for nom, s in
         (("modele", s_mod), ("recents", s_date), ("bm25", s_bm25), ("sens", s_sens))}
    e_rec, e_bm, e_sens = ecart(A["modele"], A["recents"]), ecart(A["modele"], A["bm25"]), ecart(A["sens"], A["recents"])
    atteint = all(e.get("intervalle_90", [0])[0] > 0 for e in (e_rec, e_bm))
    # secondaires (descriptives)
    avec_rang = [x for x in lignes if isinstance(x.get("rang"), int)]
    tranches = {"1-3": (1, 3), "4-10": (4, 10), "11+": (11, 10 ** 6)}
    position = {k: {"notes": len(v := [x for x in avec_rang if lo <= x["rang"] <= hi]),
                    "part_oui": round(sum(x["note"] for x in v) / len(v), 3) if v else None}
                for k, (lo, hi) in tranches.items()}
    sec_rang = None
    if len(avec_rang) >= 100:
        ids = {id(x) for x in avec_rang}
        sec_rang = ecart(auc_par_recherche(lignes, s_mod, lambda i: dans_test(i) and id(lignes[i]) in ids),
                         auc_par_recherche(lignes, s_date, lambda i: dans_test(i) and id(lignes[i]) in ids))
    par_origine = {o: ecart(auc_par_recherche(lignes, s_mod, lambda i, o=o: dans_test(i) and lignes[i]["origine"] == o),
                            auc_par_recherche(lignes, s_date, lambda i, o=o: dans_test(i) and lignes[i]["origine"] == o))
                   for o in sorted({x["origine"] for x in lignes})}
    moy = lambda a: round(float(np.mean(list(a.values()))), 4) if a else None   # noqa: E731
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "preenregistrement": "preenregistrements/reclassement-notes.md",
            "empreinte_jugements": hashlib.sha256(jugements.read_bytes()).hexdigest(),
            **compte, "part_oui": round(float(y.mean()), 3) if len(y) else None,
            "recherches": {"apprentissage": len(appr), "test": len(test),
                           "test_mesurables": len(A["modele"])},
            "auc_moyenne_test": {k: moy(v) for k, v in A.items()},
            "modele_contre_recents": e_rec, "modele_contre_bm25": e_bm, "sens_seul_contre_recents": e_sens,
            "critere": "ATTEINT : proposer le modèle pour le tri « Utiles d'abord »" if atteint else "non atteint",
            "secondaire": {"part_oui_selon_le_rang": position, "notes_avec_rang": len(avec_rang),
                           "modele_contre_recents_notes_avec_rang": sec_rang, "par_origine": par_origine,
                           "poids_des_indices": {k: round(float(w), 3) for k, w in zip(INDICES, mod.coef_[0])}}}


def principal() -> int:
    import preselection
    r = calculer(ri.ouvrir(), JUGEMENTS, preselection.plongeur_fastembed())
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: r[k] for k in ("retenues", "recherches", "auc_moyenne_test", "critere")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
