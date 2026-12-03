"""Banc de l'index propre contre Keenable (preenregistrements/index-v3.md, 2026-12-03, 8 h 45).

    python index_v3.py tirer       # runner (jeton Metaculus) : requêtes = questions du bot jamais jugées + questions ouvertes récentes
    python index_v3.py etiqueter   # runner (modèle) : domaine et note hors sujet de chaque titre, domaine de chaque requête
    python index_v3.py preparer    # ici : recherche A2, A3, A4 ; fichier aveugle pour le contrôleur
    python index_v3.py noter
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

D = Path("registre/index-prototype")
V = D / "v3"
GRAINE = 20261219
MODELE = os.environ.get("MODELE_CONTEXTE") or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def tirer() -> int:
    import httpx
    J = [json.loads(l) for l in Path("registre/journal-bot.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    Q1 = json.loads((D / "requetes.json").read_text(encoding="utf-8"))["requetes"]
    vus_id, vus_t = {q["id"] for q in Q1}, {q["requete"] for q in Q1}
    bot = {}
    for x in J:                                   # questions du bot jamais jugées au premier banc
        if str(x["question_id"]) not in vus_id and x["titre"] not in vus_t:
            bot[str(x["question_id"])] = {"id": str(x["question_id"]), "requete": x["titre"], "origine": "bot"}
    tous_bot = {str(x["question_id"]) for x in J}
    tete = {"Authorization": f"Token {os.environ.get('METACULUS_TOKEN', '')}", "Accept": "application/json"}
    ouvertes = []
    with httpx.Client(timeout=40, headers=tete) as c:
        for off in range(0, 400, 100):
            r = c.get("https://www.metaculus.com/api/posts/", params={"statuses": "open", "forecast_type": "binary",
                      "limit": 100, "offset": off, "order_by": "-published_at"})
            if r.status_code == 429:
                time.sleep(30)
                continue
            r.raise_for_status()
            for p in r.json().get("results") or []:
                q = p.get("question") or {}
                if q.get("type") == "binary" and str(p["id"]) not in tous_bot and (p.get("published_at") or "") >= "2026-11-19":
                    ouvertes.append({"id": str(p["id"]), "requete": p.get("title") or q.get("title") or "",
                                     "origine": "metaculus_ouverte"})      # titre seul, jamais la prévision de la foule
            time.sleep(0.5)
    ouvertes = list({x["id"]: x for x in ouvertes if x["requete"]}.values())
    tir = random.Random(GRAINE).sample(sorted(ouvertes, key=lambda x: int(x["id"])), min(30, len(ouvertes)))
    V.mkdir(parents=True, exist_ok=True)
    Q = sorted(bot.values(), key=lambda x: int(x["id"])) + tir
    (V / "requetes.json").write_text(json.dumps({"tire_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                                 "graine": GRAINE, "requetes": Q}, ensure_ascii=False, indent=0),
                                     encoding="utf-8")
    print(f"{len(bot)} questions du bot ; {len(ouvertes)} ouvertes récentes, {len(tir)} tirées ; total {len(Q)}")
    return 0


def _index():
    sys.path.insert(0, ".")
    from index_recherche import normaliser, titre_valable
    vus, vus_t, T = set(), set(), []
    for l in (D / "titres.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            c = normaliser(x["titre"])
            if x["url"] not in vus and c not in vus_t and titre_valable(x["titre"]):
                vus.add(x["url"]); vus_t.add(c)
                T.append(x)
    return T


def etiqueter() -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer
    import filtre_bruit as fb
    desc = json.loads((D / "domaines-v2" / "descriptions.json").read_text(encoding="utf-8"))["domaines"]
    noms = list(desc)
    m = SentenceTransformer(MODELE, device="cpu")
    Vd = [m.encode(desc[k], normalize_embeddings=True) for k in noms]
    H = m.encode(fb.HORS_SUJET, normalize_embeddings=True)

    def lire(textes):
        t = m.encode(textes, normalize_embeddings=True, batch_size=128, show_progress_bar=False)
        S = np.stack([(t @ v.T).max(1) for v in Vd], 1)
        return S.argmax(1), S.max(1), (t @ H.T).max(1)

    T = _index()
    with (V / "etiquettes.jsonl").open("w", encoding="utf-8") as f:
        for a in range(0, len(T), 4096):
            lot = T[a:a + 4096]
            arg, dom, hs = lire([x["titre"][:300] for x in lot])
            for i, x in enumerate(lot):
                f.write(json.dumps({"url": x["url"], "domaine": noms[arg[i]], "hors_sujet": bool(hs[i] > dom[i]),
                                    "liste": bool(fb.R_LISTE.search(x["titre"]))}) + "\n")
            print(f"{a + len(lot)} / {len(T)}", flush=True)
    Q = json.loads((V / "requetes.json").read_text(encoding="utf-8"))
    arg, _, _ = lire([q["requete"] for q in Q["requetes"]])
    for q, a in zip(Q["requetes"], arg):
        q["domaine"] = noms[a]
    (V / "requetes.json").write_text(json.dumps(Q, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(T)} titres étiquetés ; {len(Q['requetes'])} requêtes")
    return 0


def preparer() -> int:
    import index_recherche as ir
    T = _index()
    E = {}
    for l in (V / "etiquettes.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            x = json.loads(l)
            E[x["url"]] = x
    I = ir.IndexV2(T)                              # mêmes titres (déjà nettoyés) : A2 = index v2 tel quel
    Q = json.loads((V / "requetes.json").read_text(encoding="utf-8"))["requetes"]
    K = json.loads((V / "keenable.json").read_text(encoding="utf-8"))
    h = random.Random(GRAINE)
    aveugle, cles = [], {}
    for q in Q:
        cand = I.chercher(q["requete"], k=400)    # ordre BM25 (avec filtre des entités) ; les bras ne font que réordonner
        a2 = cand[:5]
        propres = [x for x in cand if not E.get(x["url"], {}).get("liste")]
        a3 = sorted(propres, key=lambda x: E.get(x["url"], {}).get("hors_sujet", False))[:5]          # tri stable
        a4 = sorted(propres, key=lambda x: (E.get(x["url"], {}).get("hors_sujet", False),
                                            E.get(x["url"], {}).get("domaine") != q.get("domaine")))[:5]
        res = {}
        for mot, liste in (("A2", a2), ("A3", a3), ("A4", a4)):
            for x in liste:
                res.setdefault(x["url"], {"titre": x["titre"], "domaine": x["domaine"], "date": x.get("date"),
                                          "moteurs": []})["moteurs"].append(mot)
        for x in (K.get(q["id"]) or {}).get("resultats") or []:
            mm = re.match(r"\[(.*?)\]\s*(.*?)\s+—\s+(\S+)", x["ligne"])
            titre = mm.group(2) if mm else x["ligne"]
            date = None if not mm or mm.group(1) == "s.d." else mm.group(1)
            res.setdefault(x["url"], {"titre": titre, "domaine": urlparse(x["url"]).netloc.removeprefix("www."),
                                      "date": date, "moteurs": []})["moteurs"].append("K")
        items = list(res.items())
        h.shuffle(items)
        aveugle.append({"id": q["id"], "question": q["requete"],
                        "resultats": [{"r": k, "titre": v["titre"], "domaine": v["domaine"], "date": v["date"]}
                                      for k, (_, v) in enumerate(items)]})
        cles[q["id"]] = {"origine": q["origine"], "resultats": [{"r": k, "url": u, "domaine": v["domaine"],
                                                                 "moteurs": v["moteurs"]} for k, (u, v) in enumerate(items)]}
    (V / "aveugle.json").write_text(json.dumps(aveugle, ensure_ascii=False, indent=0), encoding="utf-8")
    (V / "cles.json").write_text(json.dumps(cles, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(T)} titres ; {len(Q)} requêtes ; {sum(len(a['resultats']) for a in aveugle)} résultats à juger")
    return 0


def noter() -> int:
    C = json.loads((V / "cles.json").read_text(encoding="utf-8"))
    J = {x["id"]: {r["r"]: bool(r["utile"]) for r in x["jugements"]}
         for x in json.loads((V / "jugements.json").read_text(encoding="utf-8"))}
    M = ("A2", "A3", "A4", "K")
    st = {m: {"succes": 0, "utiles": 0, "rendus": 0} for m in M}
    compl = {m: 0 for m in ("A2", "A3", "A4")}
    n = 0
    for qid, c in C.items():
        if qid not in J:
            continue
        n += 1
        dom_k = {r["domaine"] for r in c["resultats"] if "K" in r["moteurs"]}
        for m in M:
            mine = [r for r in c["resultats"] if m in r["moteurs"]]
            u = [r for r in mine if J[qid].get(r["r"])]
            st[m]["succes"] += bool(u); st[m]["utiles"] += len(u); st[m]["rendus"] += len(mine)
            if m != "K":
                compl[m] += any(r["domaine"] not in dom_k for r in u)
    res = {m: {"succes_a_5": round(s["succes"] / n, 4),
               "precision_a_5": round(s["utiles"] / s["rendus"], 4) if s["rendus"] else None,
               "resultats_rendus": s["rendus"]} for m, s in st.items()}
    for m in compl:
        res[m]["complementarite"] = round(compl[m] / n, 4)
    meilleur = max(res[m]["succes_a_5"] for m in ("A2", "A3", "A4"))
    out = {"n_questions": n, "moteurs": res,
           "apporte": bool(meilleur >= 0.8 * res["K"]["succes_a_5"] or max(compl.values()) / n >= 0.15),
           "passe_le": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    (V / "resultat.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit({"tirer": tirer, "etiqueter": etiqueter, "preparer": preparer, "noter": noter}[sys.argv[1]]())
