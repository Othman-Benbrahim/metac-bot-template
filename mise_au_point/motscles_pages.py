"""Essai « mots-clés de la page entière » (préenregistrement : preenregistrements/motscles-pages.md, commit 76101b91,
écrit avant ce code). Sur le serveur, où sont l'index et les vecteurs :

    uv run --with yake==0.7.3 --with trafilatura==2.4.0 --with langdetect==1.0.9 \
        python -u mise_au_point/motscles_pages.py extraire [minutes]
    uv run python -u mise_au_point/motscles_pages.py banc
    uv run python -u mise_au_point/motscles_pages.py retirer

extraire : lit les pages du champ pas encore vues (docs.mots_page NULL), s'arrête après `minutes` (90 par défaut) ;
           relançable. Le texte de la page reste en mémoire ; seuls 25 mots-clés YAKE sont écrits.
banc     : C contre CK sur les 60 questions du banc 1, juge à l'aveugle, un seul passage →
           registre/motscles-pages.json. Refuse de tourner tant que des pages du champ n'ont pas été vues.
retirer  : supprime l'index séparé docs_fts_k et vide la colonne mots_page (si les critères ne tiennent pas).
"""
from __future__ import annotations

import json
import queue
import random
import sys
import threading
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

import recherche_hybride as rh  # noqa: E402
import recherche_index as ri  # noqa: E402

DEBUT, FIN = "2026-09-23", "2026-12-06"
GENRES = ("flux", "brief", "")
N_MOTS, N_GRAMMES = 25, 3
ECART_S = 2.0            # une page par site toutes les 2 s au plus
OUVRIERS = 24            # sites lus en parallèle
MAX_OCTETS = 3_000_000
SURETE = 0.95
DATE_BANC = date(2026, 12, 7)      # date du banc 1 : même fenêtre de 60 jours
SORTIE = ICI / "registre" / "motscles-pages.json"
SUIVI = ICI / "registre" / "motscles-pages-extraction.json"


# ---------- index séparé ----------

def preparer(c) -> None:
    """Ajoute docs.mots_page et l'index séparé docs_fts_k (titre, mots, titre_fr, mots_page). docs_fts n'est pas touché."""
    colonnes = {r[1] for r in c.execute("PRAGMA table_info(docs)")}
    if "mots_page" not in colonnes:
        c.execute("ALTER TABLE docs ADD COLUMN mots_page TEXT")
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts_k USING fts5(titre, mots, titre_fr, mots_page, "
              "content='docs', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2')")
    c.commit()


def reconstruire(c) -> None:
    c.execute("INSERT INTO docs_fts_k(docs_fts_k) VALUES('rebuild')")
    c.commit()


def retirer(c) -> None:
    c.execute("DROP TABLE IF EXISTS docs_fts_k")
    colonnes = {r[1] for r in c.execute("PRAGMA table_info(docs)")}
    if "mots_page" in colonnes:
        c.execute("UPDATE docs SET mots_page = NULL")
    c.commit()


def champ_sql() -> tuple[str, tuple]:
    return (f"genre IN ({','.join('?' * len(GENRES))}) AND substr(COALESCE(date, ''), 1, 10) BETWEEN ? AND ?",
            (*GENRES, DEBUT, FIN))


def a_faire(c) -> list[tuple[int, str]]:
    w, p = champ_sql()
    return c.execute(f"SELECT rowid, lien FROM docs WHERE mots_page IS NULL AND {w} ORDER BY rowid", p).fetchall()


def comptes(c) -> dict:
    w, p = champ_sql()
    n, vus, vides = c.execute(f"SELECT COUNT(*), SUM(mots_page IS NOT NULL), SUM(mots_page = '') FROM docs WHERE {w}",
                              p).fetchone()
    return {"champ": n or 0, "vus": vus or 0, "sans_mots": vides or 0, "reste": (n or 0) - (vus or 0)}


# ---------- extraction ----------

def langue(texte: str) -> str:
    try:
        from langdetect import DetectorFactory, detect_langs
        DetectorFactory.seed = 0
        m = detect_langs(texte[:3000])[0]
        return m.lang[:2] if m.prob >= SURETE else ""
    except Exception:
        return ""


def mots_cles(texte: str) -> str:
    """25 expressions YAKE (1 à 3 mots), en minuscules, séparées par « ; ». '' si texte trop court."""
    import yake
    if len((texte or "").split()) < 30:
        return ""
    lan = langue(texte) or "xx"          # code inconnu : YAKE prend sa liste de mots vides neutre
    k = yake.KeywordExtractor(lan=lan, n=N_GRAMMES, top=N_MOTS)
    vus, out = set(), []
    for expr, _ in k.extract_keywords(texte):
        e = " ".join(expr.lower().split())
        if e and e not in vus:
            vus.add(e)
            out.append(e)
    return " ; ".join(out[:N_MOTS])


def lire_page(client, lien: str) -> str:
    """Mots-clés de la page, ou '' (robots.txt refuse, erreur, page illisible). Le texte n'est jamais écrit."""
    import politesse
    import trafilatura
    try:
        if not lien.startswith("http") or not politesse.autorise(client, lien):
            return ""
        r = client.get(lien, headers={"User-Agent": politesse.UA}, timeout=20)
        if r.status_code >= 400 or "html" not in r.headers.get("content-type", "html").lower():
            return ""
        texte = trafilatura.extract(r.text[:MAX_OCTETS], include_comments=False, include_tables=False) or ""
        return mots_cles(texte)
    except Exception:
        return ""


def par_site(lignes: list[tuple[int, str]]) -> dict[str, list[tuple[int, str]]]:
    d = defaultdict(list)
    for rowid, lien in lignes:
        d[urlparse(lien).netloc.lower()].append((rowid, lien))
    return d


def extraire(c, minutes: float = 90, lire=None, ecart: float = ECART_S) -> dict:
    import httpx
    preparer(c)
    lignes = a_faire(c)
    sites = par_site(lignes)
    fin = time.monotonic() + minutes * 60
    sortie: queue.Queue = queue.Queue()
    file_sites: queue.Queue = queue.Queue()
    for s in sorted(sites, key=lambda s: -len(sites[s])):        # les gros sites d'abord : ce sont les plus longs
        file_sites.put(s)

    def ouvrier():
        with httpx.Client(follow_redirects=True) as client:
            lecteur = lire or (lambda lien: lire_page(client, lien))
            while time.monotonic() < fin:
                try:
                    s = file_sites.get_nowait()
                except queue.Empty:
                    return
                for rowid, lien in sites[s]:
                    if time.monotonic() >= fin:
                        return
                    t0 = time.monotonic()
                    sortie.put((rowid, lecteur(lien)))
                    attente = ecart - (time.monotonic() - t0)
                    if attente > 0:
                        time.sleep(attente)

    fils = [threading.Thread(target=ouvrier, daemon=True) for _ in range(min(OUVRIERS, max(1, len(sites))))]
    for f in fils:
        f.start()
    ecrits, avec = 0, 0

    def vider():
        nonlocal ecrits, avec
        lot = []
        while True:
            try:
                lot.append(sortie.get_nowait())
            except queue.Empty:
                break
        if lot:
            c.executemany("UPDATE docs SET mots_page = ? WHERE rowid = ?", [(m, r) for r, m in lot])
            c.commit()
            ecrits += len(lot)
            avec += sum(1 for _, m in lot if m)
    dernier = time.monotonic()
    while any(f.is_alive() for f in fils):
        time.sleep(2)
        vider()
        if time.monotonic() - dernier > 300:
            print(f"pages vues : {ecrits} (avec mots-clés : {avec})", flush=True)
            dernier = time.monotonic()
    vider()
    reconstruire(c)
    res = {"vues_ce_passage": ecrits, "avec_mots_ce_passage": avec, "sites": len(sites), **comptes(c)}
    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


# ---------- banc ----------

def lexical_k(c, q: str, fenetre: dict, n: int = 100) -> list[str]:
    """Comme rh.lexical, mais dans l'index séparé qui contient aussi les mots-clés de la page."""
    mots = rh.mots_requete(q)
    if not mots:
        return []
    expr = "{titre mots titre_fr mots_page} : (" + " OR ".join(f'"{m}"' for m in mots) + ")"
    lignes = c.execute("SELECT d.lien FROM docs_fts_k JOIN docs d ON d.rowid = docs_fts_k.rowid WHERE docs_fts_k MATCH ? "
                       "ORDER BY bm25(docs_fts_k) LIMIT 2000", (expr,)).fetchall()
    return [l for (l,) in lignes if l in fenetre][:n]


def versions(c, v, q: dict, plongeur, auj: date = DATE_BANC) -> tuple[dict, dict]:
    import banc_recherche_hybride as b
    from datetime import timedelta
    fen = rh.candidats(c, (auj - timedelta(days=b.FENETRE_JOURS)).isoformat(), b.echeance(q))
    sens = rh.sens(v, q["question"], fen, plongeur)
    return {"C": rh.rrf([rh.lexical(c, q["question"], fen), sens]),
            "CK": rh.rrf([lexical_k(c, q["question"], fen), sens])}, fen


def utiles(x: dict, v: str, top: int = 5) -> int:
    return sum(x["jugements"].get(l, False) for l in x["top"][v][:top])


def criteres(par_q: list[dict]) -> dict:
    import banc_recherche_hybride as b
    b_jugees = b.JUGEES
    try:
        b.JUGEES = ["C", "CK"]
        m = b.mesures(par_q)
    finally:
        b.JUGEES = b_jugees
    e = b.ecart(par_q, "CK", "C")
    gagnees = [x["id"] for x in par_q if utiles(x, "C") == 0 and utiles(x, "CK") > 0]
    perdues = [x["id"] for x in par_q if utiles(x, "C") > 0 and utiles(x, "CK") == 0]
    c1, c2, c3 = e["gagne"], len(gagnees) >= 5, len(perdues) <= 2
    return {"mesures": m, "CK_contre_C": e, "questions_gagnees": gagnees, "questions_perdues": perdues,
            "critere_1": c1, "critere_2": c2, "critere_3": c3, "verdict_etendre": bool(c1 and c2 and c3)}


def banc(c, v, plongeur, questions, juger, compteur) -> dict:
    rng = random.Random(20261209)
    par_q, sans_juge = [], 0
    for i, q in enumerate(questions, 1):
        top, fen = versions(c, v, q, plongeur)
        union = sorted({l for k in ("C", "CK") for l in top[k][:5]})
        rng.shuffle(union)
        ids = {str(j + 1): l for j, l in enumerate(union)}
        j = juger(q, [(k, fen[l][0], fen[l][2]) for k, l in ids.items()], compteur)
        if j is None:
            sans_juge += 1
            continue
        par_q.append({"id": q["id"], "question": q["question"], "top": {k: top[k][:5] for k in top},
                      "jugements": {ids[k]: u for k, u in j.items() if k in ids},
                      "titres": {l: fen[l][0] for l in union}})
        print(f"{i}/{len(questions)} jugée ({len(union)} titres)", flush=True)
    res = {"preenregistrement": "preenregistrements/motscles-pages.md", "date": date.today().isoformat(),
           "date_fenetre": DATE_BANC.isoformat(), "questions_jugees": len(par_q), "sans_juge": sans_juge}
    if par_q:
        res.update(criteres(par_q))
    res["detail"] = par_q
    return res


def principal(argv: list[str]) -> int:
    c = ri.ouvrir()
    c.execute("PRAGMA busy_timeout = 60000")
    action = argv[0] if argv else ""
    if action == "extraire":
        res = extraire(c, float(argv[1]) if len(argv) > 1 else 90)
        res["date"] = date.today().isoformat()
        SUIVI.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")   # comptes seulement
        return 0
    if action == "retirer":
        retirer(c)
        print("colonne vidée, index séparé retiré")
        return 0
    if action == "banc":
        import banc_recherche_hybride as b
        import decouverte_ia as dia
        import preselection
        preparer(c)
        k = comptes(c)
        print(json.dumps(k, ensure_ascii=False), flush=True)
        if k["reste"] > 0:
            print("des pages du champ n'ont pas encore été vues : relancer l'extraction d'abord")
            return 1
        if SORTIE.exists():
            print("banc déjà passé (un seul passage) :", SORTIE)
            return 1
        reconstruire(c)
        dia.MAX_APPELS = max(dia.MAX_APPELS, 2 * b.N_QUESTIONS)
        compteur = dia.Compteur()
        res = banc(c, rh.ouvrir_vecteurs(), preselection.plongeur_fastembed(), b.questions(),
                   lambda q, docs, cpt: b.juger(q, docs, cpt), compteur)
        res.update({"extraction": k, "modeles": dict(compteur.modeles), "appels": compteur.appels,
                    "jetons": [compteur.entree, compteur.sortie]})
        SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({x: res.get(x) for x in ("questions_jugees", "sans_juge", "mesures", "CK_contre_C",
                                                  "questions_gagnees", "questions_perdues", "critere_1", "critere_2",
                                                  "critere_3", "verdict_etendre", "modeles")}, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
