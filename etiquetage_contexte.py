"""Étiquetage par le sens de la phrase entière (preenregistrements/etiquetage-contexte.md, 2026-12-02, 20 h 35).

La mécanique (étiqueteur v2) propose des étiquettes ; un petit modèle qui lit le titre entier garde ou écarte chacune.
Deux bras : E (plongements de phrase, sans apprentissage) et S (SetFit, appris sur les titres déjà jugés).
Lieux (« espace: ») toujours gardés.

    python etiquetage_contexte.py preparer   # ici : échantillon de test, données de développement, textes des étiquettes
    python etiquetage_contexte.py calculer   # workflow GitHub (modèles téléchargés là-bas) : décisions des deux bras
    python etiquetage_contexte.py noter      # un seul passage
Ne dépend d'aucun module du dépôt pour « calculer » (le runner n'installe que les paquets du modèle).
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

D = Path("registre/index-prototype")
C = D / "contexte"
import os
MODELE = os.environ.get("MODELE_CONTEXTE") or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # variable : essai local seulement
GRAINE = 20261213
PRECISION_DEV = 0.88

FAMILLES = {   # descriptions écrites avant tout calcul ; le modèle lit le sens, pas des mots-clés
    "distinction_classement": "prix, récompense ou classement (Nobel, Oscar, palmarès, personne la plus riche)",
    "sport": "compétition sportive, match, tournoi, résultat sportif",
    "election": "élection politique, scrutin, sondage d'intentions de vote, candidat",
    "maintien": "maintien ou départ d'un dirigeant de son poste, démission, destitution",
    "rencontre": "rencontre, visite ou sommet entre dirigeants ou responsables",
    "accord_conflit": "cessez-le-feu, trêve, accord de paix, échange d'otages ou de prisonniers",
    "accord_general": "accord, traité, pacte ou adhésion entre États ou organisations",
    "conflit_escalade": "guerre, attaque armée, frappe militaire, coup d'État, escalade d'un conflit",
    "justice": "procès, tribunal, décision de justice, inculpation, condamnation, arrestation",
    "banque_centrale": "banque centrale, taux directeur, politique monétaire",
    "marche_prix": "prix ou cours sur un marché : action, indice boursier, matière première, monnaie, cryptomonnaie",
    "statistique_publiee": "statistique officielle publiée : inflation, PIB, chômage, nombre de cas, record mesuré",
    "climat_catastrophe": "catastrophe naturelle ou événement climatique : ouragan, séisme, inondation, sécheresse",
    "sante_epidemie": "épidémie, maladie infectieuse, virus, vaccin, santé publique",
    "autorisation_reglementaire": "autorisation, interdiction, régulation, sanction, droits de douane, contrôle des exportations",
    "procedure_legislative": "loi, projet de loi, vote au parlement, budget, procédure législative",
    "action_executive": "décision d'un exécutif : décret, nomination, déploiement, déclaration d'urgence",
    "entreprise": "vie d'une entreprise : acquisition, fusion, résultats financiers, levée de fonds, licenciements",
    "technologie_ia": "technologie, intelligence artificielle, puces, logiciels, espace, cybersécurité",
    "jalon_projet": "étape d'un projet : lancement, mise en service, achèvement, livraison",
}


def _txt_comp(c: str, termes: dict) -> str:
    lis = c.replace(":", " — ").replace("-", " ").replace("_", " ")
    return lis      # sans exemples de termes : ils ramèneraient la reconnaissance par mots-clés (« Musk »)


# --------------------------------------------------------------------------- ici (pas de modèle)
def preparer() -> int:
    sys.path.insert(0, ".")
    import index_etiquetage as ie
    lex = ie.lexique_v2(Path("../lecteur-local/listes/valides.txt"))
    termes = {}
    for l in Path("../lecteur-local/listes/valides.txt").read_text(encoding="utf-8").splitlines():
        p = [x.strip() for x in l.split("|")]
        if l.startswith("+") and len(p) >= 4:
            for c in p[3].split(";"):
                c = c.strip()
                if c and p[1] and len(termes.setdefault(c, [])) < 5 and p[1] not in termes[c]:
                    termes[c].append(p[1])
    titres = {}
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            titres.setdefault(x["url"], x["titre"])
    # développement : tout ce qui a déjà été jugé (trois échantillons)
    dev, deja = [], set()
    for ech, jug in (("etiquetage-echantillon.json", "etiquetage-jugements.json"),
                     ("etiquetage-echantillon-v2.json", "etiquetage-jugements-v2.json"),
                     ("etiquetage-echantillon-v3.json", "etiquetage-jugements-v3.json")):
        A = {a["n"]: a for a in json.loads((D / ech).read_text(encoding="utf-8"))}
        for j in json.loads((D / jug).read_text(encoding="utf-8")):
            t = A[j["n"]]["titre"]
            deja.add(t)
            for x in j["compartiments"]:
                if not x["compartiment"].startswith("espace:"):
                    dev.append({"titre": t, "type": "c", "etiquette": x["compartiment"], "juste": bool(x["juste"])})
            if j.get("famille"):
                dev.append({"titre": t, "type": "f", "etiquette": j["famille"]["famille"],
                            "juste": bool(j["famille"]["juste"])})
    E = [json.loads(l) for l in (D / "etiquettes-v2.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    E = [e for e in E if (e["compartiments"] or e["famille"]) and titres[e["url"]] not in deja]
    tir = random.Random(GRAINE).sample(E, 200)
    test = [{"n": i, "titre": titres[e["url"]], "domaine": e["domaine"], "compartiments_proposes": e["compartiments"],
             "famille_proposee": e["famille"], "termes_reconnus": e["termes"]} for i, e in enumerate(tir, 1)]
    textes = {c: _txt_comp(c, termes) for c in {x["etiquette"] for x in dev if x["type"] == "c"} |
              {c for t in test for c in t["compartiments_proposes"] if not c.startswith("espace:")} |
              {c for c in {x["etiquette"] for x in dev if x["type"] == "c"} for c in [c.split(":")[0]]}}
    textes.update({f: FAMILLES[f] for f in FAMILLES})
    C.mkdir(parents=True, exist_ok=True)
    (C / "dev.json").write_text(json.dumps(dev, ensure_ascii=False, indent=0), encoding="utf-8")
    (C / "test.json").write_text(json.dumps(test, ensure_ascii=False, indent=0), encoding="utf-8")
    (C / "textes-etiquettes.json").write_text(json.dumps(textes, ensure_ascii=False, indent=0), encoding="utf-8")
    nc = sum(1 for t in test for c in t["compartiments_proposes"] if not c.startswith("espace:"))
    print(f"dev : {len(dev)} décisions jugées ({sum(x['juste'] for x in dev)} justes) ; test : 200 titres, "
          f"{nc} compartiments non géographiques, {sum(1 for t in test if t['famille_proposee'])} familles")
    return 0


# --------------------------------------------------------------------------- runner (modèles)
def _paires_test(test):
    out = []
    for t in test:
        for c in t["compartiments_proposes"]:
            if not c.startswith("espace:"):
                out.append({"n": t["n"], "titre": t["titre"], "type": "c", "etiquette": c})
        if t["famille_proposee"]:
            out.append({"n": t["n"], "titre": t["titre"], "type": "f", "etiquette": t["famille_proposee"]})
    return out


def _seuil(scores, justes) -> float:
    """Plus petit seuil dont la précision sur le développement atteint PRECISION_DEV (sinon le plus exigeant)."""
    cand = sorted(set(scores))
    for s in cand:
        g = [j for x, j in zip(scores, justes) if x >= s]
        if g and sum(g) / len(g) >= PRECISION_DEV:
            return float(s)
    return float(cand[-1]) if cand else 1.0


def calculer() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    dev = json.loads((C / "dev.json").read_text(encoding="utf-8"))
    test = _paires_test(json.loads((C / "test.json").read_text(encoding="utf-8")))
    textes = json.loads((C / "textes-etiquettes.json").read_text(encoding="utf-8"))
    out = {"modele": MODELE, "calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "seuils": {}}

    # Bras E : similarité entre le titre et la description de l'étiquette
    m = SentenceTransformer(MODELE, device="cpu")
    def sims(P):
        a = m.encode([p["titre"] for p in P], normalize_embeddings=True, batch_size=64)
        b = m.encode([textes[p["etiquette"]] for p in P], normalize_embeddings=True, batch_size=64)
        return (a * b).sum(1).tolist()
    sd, st = sims(dev), sims(test)
    for ty in ("c", "f"):
        idx = [i for i, x in enumerate(dev) if x["type"] == ty]
        out["seuils"][f"E_{ty}"] = _seuil([sd[i] for i in idx], [dev[i]["juste"] for i in idx])
    for p, s in zip(test, st):
        p["E_score"] = round(s, 4)
        p["E_garde"] = s >= out["seuils"][f"E_{p['type']}"]

    # Bras S : SetFit, paire « titre — étiquette » → juste ou non ; seuil sur prédictions hors pli (3 plis)
    from datasets import Dataset
    from setfit import SetFitModel, Trainer, TrainingArguments

    def entree(p):
        return f"{p['titre']} </s> {textes[p['etiquette']]}"

    def entrainer(P):
        mod = SetFitModel.from_pretrained(MODELE)
        args = TrainingArguments(batch_size=32, num_epochs=1, num_iterations=5, seed=GRAINE)
        tr = Trainer(model=mod, args=args, train_dataset=Dataset.from_dict(
            {"text": [entree(p) for p in P], "label": [int(p["juste"]) for p in P]}))
        tr.train()
        return mod

    titres_dev = sorted({x["titre"] for x in dev})
    random.Random(GRAINE).shuffle(titres_dev)
    pli = {t: i % 3 for i, t in enumerate(titres_dev)}        # plis par titre : pas de fuite d'un titre
    hors = [None] * len(dev)
    for k in range(3):
        mod = entrainer([x for x in dev if pli[x["titre"]] != k])
        idx = [i for i, x in enumerate(dev) if pli[x["titre"]] == k]
        pr = mod.predict_proba([entree(dev[i]) for i in idx])
        for i, q in zip(idx, np.asarray(pr)[:, 1].tolist()):
            hors[i] = q
        print(f"pli {k} fait", flush=True)
    for ty in ("c", "f"):
        idx = [i for i, x in enumerate(dev) if x["type"] == ty]
        out["seuils"][f"S_{ty}"] = _seuil([hors[i] for i in idx], [dev[i]["juste"] for i in idx])
    mod = entrainer(dev)
    pt = np.asarray(mod.predict_proba([entree(p) for p in test]))[:, 1].tolist()
    for p, q in zip(test, pt):
        p["S_score"] = round(q, 4)
        p["S_garde"] = q >= out["seuils"][f"S_{p['type']}"]
    out["decisions"] = [{k: v for k, v in p.items() if k != "titre"} for p in test]
    (C / "decisions.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(json.dumps(out["seuils"]), len(test), "décisions")
    return 0


# --------------------------------------------------------------------------- notation (un seul passage)
def noter() -> int:
    J = {j["n"]: j for j in json.loads((C / "jugements.json").read_text(encoding="utf-8"))}
    R = json.loads((C / "decisions.json").read_text(encoding="utf-8"))
    juste = {}
    for n, j in J.items():
        for x in j["compartiments"]:
            juste[(n, "c", x["compartiment"])] = bool(x["juste"])
        if j.get("famille"):
            juste[(n, "f", j["famille"]["famille"])] = bool(j["famille"]["juste"])
    res = {"passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "seuils": R["seuils"]}
    for bras in ("v2", "E", "S"):
        for ty, nom in (("c", "compartiments"), ("f", "familles")):
            P = [p for p in R["decisions"] if p["type"] == ty]
            g = [juste[(p["n"], ty, p["etiquette"])] for p in P if bras == "v2" or p[f"{bras}_garde"]]
            tot_justes = sum(juste[(p["n"], ty, p["etiquette"])] for p in P)
            prec = sum(g) / len(g) if g else None
            garde = sum(g) / tot_justes if tot_justes else None
            res[f"{bras}_{nom}"] = {"gardees": len(g), "justes": sum(g), "precision": round(prec, 4) if prec is not None else None,
                                    "part_des_justes_gardee": round(garde, 4) if garde is not None else None,
                                    "atteint": bool(prec is not None and garde is not None and prec >= 0.85 and garde >= 0.70)}
    lieux = [x["juste"] for j in J.values() for x in j["compartiments"] if x["compartiment"].startswith("espace:")]
    res["lieux"] = {"jugees": len(lieux), "justes": sum(lieux)}
    (C / "resultat.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit({"preparer": preparer, "calculer": calculer, "noter": noter}[sys.argv[1]]())
