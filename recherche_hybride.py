"""Recherche hybride : mots et sens en parallèle, fusion par les rangs (2026-12-07 ; banc préenregistré
preenregistrements/recherche-hybride.md, d'après Gangopadhyay 2026). Rien n'est en service avant le verdict du banc.

- vecteurs : un vecteur par titre de l'index (modèle déjà en service, preselection.MODELE), dans un fichier à part
  (~/alphabet/recherche/vecteurs.sqlite, clé = lien), calculé une fois puis au fil des nouveaux articles ;
- lexical : mots de la requête en « OU », classés par BM25 (FTS5) ;
- sens : similarité cosinus entre la requête et les titres ;
- rrf : fusion des rangs réciproques, score = Σ 1 / (k + rang), k = 60 ; rien à étalonner quand l'index grossit ;
- reclasser : cross-encoder (fastembed) sur les premiers résultats.
    uv run python recherche_hybride.py vecteurs      # calcule les vecteurs manquants
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import recherche_index as ri

VECTEURS = ri.INDEX.parent / "vecteurs.sqlite"
K_RRF = 60
RECLASSEUR = "Xenova/ms-marco-MiniLM-L-6-v2"
VIDES = set("will the a an of to in on at by for and or is are be as with from before after than more less least "
            "any what who which when how does did do has have had this that these those its it their there end "
            "le la les un une des du de et ou en au aux sur pour par avec dans est sera".split())
_CACHE: dict = {}


def ouvrir_vecteurs(f: Path = VECTEURS) -> sqlite3.Connection:
    f.parent.mkdir(parents=True, exist_ok=True)
    v = sqlite3.connect(f)
    v.execute("CREATE TABLE IF NOT EXISTS vec (lien TEXT PRIMARY KEY, v BLOB)")
    return v


def calculer_vecteurs(c, v, plongeur, lot: int = 256, maxi: int | None = None, depuis: str | None = None) -> int:
    """Vecteurs des titres absents du fichier (float16, normalisés), datés depuis `depuis` si donné. Renvoie le nombre
    ajouté."""
    import numpy as np
    connus = {l for (l,) in v.execute("SELECT lien FROM vec")}
    sql, arg = "SELECT lien, titre FROM docs WHERE COALESCE(titre, '') != ''", ()
    if depuis:
        sql, arg = sql + " AND substr(COALESCE(date, ''), 1, 10) >= ?", (depuis,)
    a_faire = [(l, t) for l, t in c.execute(sql, arg) if l not in connus]
    if maxi:
        a_faire = a_faire[:maxi]
    n = 0
    for i in range(0, len(a_faire), lot):
        part = a_faire[i:i + lot]
        m = np.asarray(plongeur([t for _, t in part]), dtype=np.float32)
        m /= np.linalg.norm(m, axis=1, keepdims=True) + 1e-12
        v.executemany("INSERT OR REPLACE INTO vec VALUES (?, ?)",
                      [(l, m[j].astype(np.float16).tobytes()) for j, (l, _) in enumerate(part)])
        v.commit()
        n += len(part)
    return n


def candidats(c, depuis: str, fin: str = "9999", genres=ri.ESPACES["actualite"]) -> dict[str, tuple]:
    """Documents de la fenêtre : lien → (titre, date, source, genre, titre_fr)."""
    q = (f"SELECT lien, titre, date, source, genre, COALESCE(titre_fr, '') FROM docs WHERE genre IN "
         f"({','.join('?' * len(genres))}) AND substr(COALESCE(date, ''), 1, 10) >= ? AND substr(COALESCE(date, ''), 1, 10) <= ?")
    return {l: (t, d, s, g, fr) for l, t, d, s, g, fr in c.execute(q, (*genres, depuis, fin))}


def matrice(v, liens: list[str]):
    import numpy as np
    vus = {}
    for i in range(0, len(liens), 900):            # 2026-12-10 : par lots (limite de variables SQL ; fenêtre du puits)
        part = liens[i:i + 900]
        vus.update(v.execute(f"SELECT lien, v FROM vec WHERE lien IN ({','.join('?' * len(part))})", part))
    garde = [l for l in liens if l in vus]
    if not garde:
        return [], np.zeros((0, 1), dtype=np.float32)
    return garde, np.vstack([np.frombuffer(vus[l], dtype=np.float16).astype(np.float32) for l in garde])


def mots_requete(q: str) -> list[str]:
    return [w for w in re.findall(r"\w+", q or "") if len(w) > 2 and w.lower() not in VIDES][:20]


def lexical(c, q: str, fenetre: dict, n: int = 100) -> list[str]:
    mots = mots_requete(q)
    if not mots:
        return []
    expr = "{titre mots titre_fr} : (" + " OR ".join(f'"{m}"' for m in mots) + ")"
    lignes = c.execute("SELECT d.lien FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts MATCH ? "
                       "ORDER BY bm25(docs_fts) LIMIT 2000", (expr,)).fetchall()
    return [l for (l,) in lignes if l in fenetre][:n]


def sens(v, q: str, fenetre: dict, plongeur, n: int = 100) -> list[str]:
    import numpy as np
    liens, m = matrice(v, list(fenetre))
    if not liens:
        return []
    e = np.asarray(plongeur([q])[0], dtype=np.float32)
    e /= np.linalg.norm(e) + 1e-12
    s = m @ e
    ordre = np.argsort(-s)[:n]
    return [liens[i] for i in ordre]


def rrf(listes: list[list[str]], k: int = K_RRF, n: int = 100) -> list[str]:
    score: dict[str, float] = {}
    for L in listes:
        for rang, l in enumerate(L, start=1):
            score[l] = score.get(l, 0.0) + 1.0 / (k + rang)
    return sorted(score, key=lambda l: (-score[l], l))[:n]


def reclasseur():
    if "r" not in _CACHE:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        m = TextCrossEncoder(RECLASSEUR)
        _CACHE["r"] = lambda q, textes: list(m.rerank(q, textes))
    return _CACHE["r"]


def reclasser(q: str, liens: list[str], fenetre: dict, noter=None, n: int = 50) -> list[str]:
    tete, queue = liens[:n], liens[n:]
    if not tete:
        return liens
    noter = noter or reclasseur()
    scores = noter(q, [fenetre[l][0] for l in tete])
    ordre = sorted(range(len(tete)), key=lambda i: -float(scores[i]))
    return [tete[i] for i in ordre] + queue


def chercher_hybride(c, v, q: str, plongeur, n: int = 200, jours: int = 60, aujourdhui=None) -> list[dict]:
    """Version C du banc (verdict du 2026-12-07 : remplace le mode « mots ») : mots en OU classés BM25 et sens, fusion
    RRF, sur les articles des `jours` derniers jours (conditions du banc) ; puis, à la suite, les résultats plus anciens
    de l'ancienne recherche par mots (rien de perdu). Chaque résultat porte « rang_hybride » (1, 2, …) ou rien."""
    from datetime import date, timedelta
    auj = aujourdhui or date.today()
    fen = candidats(c, (auj - timedelta(days=jours)).isoformat())
    ordre = rrf([lexical(c, q, fen), sens(v, q, fen, plongeur)], n=n)
    mots = mots_requete(q)
    out = []
    for i, l in enumerate(ordre, 1):
        t, d, src, g, fr = fen[l]
        out.append({"lien": l, "titre": t, "date": d, "source": src, "genre": g, "mots": "", "titre_fr": fr, "themes": "",
                    "score": round(1.0 / (K_RRF + i), 5), "champ": ri.champ(mots, t, fr, ""), "rang_hybride": i})
    vus = {x["lien"] for x in out}
    out += [x for x in ri.chercher(c, q, n) if x["lien"] not in vus and x["lien"] not in fen]
    return out[:n]


def principal(argv: list[str]) -> int:
    if argv[1:2] == ["vecteurs"]:
        import preselection
        maxi = int(argv[2]) if len(argv) > 2 else None        # par tranches (tâche horaire), pour ne pas tenir le verrou
        n = calculer_vecteurs(ri.ouvrir(), ouvrir_vecteurs(), preselection.plongeur_fastembed(), maxi=maxi)
        print(f"vecteurs ajoutés : {n}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
