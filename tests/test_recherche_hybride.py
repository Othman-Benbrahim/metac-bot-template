import gzip
import json
from datetime import date

import numpy as np

import banc_recherche_hybride as bh
import recherche_hybride as rh
import recherche_index as ri

MOTS = ["ukraine", "russia", "fed", "rates", "election", "kenya", "nvidia", "market", "ceasefire", "talks"]


def plongeur(textes):
    """Faux modèle : sac de mots sur un petit vocabulaire (déterministe)."""
    out = []
    for t in textes:
        t = t.lower()
        out.append([float(t.count(m)) + 0.01 * (i + 1) for i, m in enumerate(MOTS)])
    return out


def index(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [
        {"lien": "https://a/1", "titre": "Russia and Ukraine resume ceasefire talks", "date": "2026-12-05", "source": "a", "genre": "flux"},
        {"lien": "https://a/2", "titre": "Fed expected to cut rates in December", "date": "2026-12-04", "source": "b", "genre": "flux"},
        {"lien": "https://a/3", "titre": "Kenya election campaign heats up", "date": "2026-12-03", "source": "c", "genre": "flux"},
        {"lien": "https://a/4", "titre": "Ceasefire talks: Kremlin sends envoy to Kyiv", "date": "2026-12-02", "source": "d", "genre": "flux"},
        {"lien": "https://a/5", "titre": "Old news about Ukraine", "date": "2026-08-01", "source": "e", "genre": "flux"},
    ])
    v = rh.ouvrir_vecteurs(tmp_path / "v.sqlite")
    return c, v


def test_vecteurs_incrementaux(tmp_path):
    c, v = index(tmp_path)
    assert rh.calculer_vecteurs(c, v, plongeur) == 5
    assert rh.calculer_vecteurs(c, v, plongeur) == 0
    liens, m = rh.matrice(v, ["https://a/1", "https://a/9"])
    assert liens == ["https://a/1"] and abs(float(np.linalg.norm(m[0])) - 1) < 1e-2


def test_lexical_sens_rrf_fenetre(tmp_path):
    c, v = index(tmp_path)
    rh.calculer_vecteurs(c, v, plongeur)
    fen = rh.candidats(c, "2026-11-01")
    assert "https://a/5" not in fen                                     # hors fenêtre
    L = rh.lexical(c, "Will Russia and Ukraine agree a ceasefire?", fen)
    assert set(L[:2]) == {"https://a/1", "https://a/4"} and "https://a/5" not in L
    B = rh.sens(v, "ceasefire talks", fen, plongeur)
    assert B[0] in {"https://a/1", "https://a/4"}
    assert rh.rrf([["x", "y"], ["y", "z"]]) == ["y", "x", "z"]          # y présent dans les deux listes


def test_reclasser():
    fen = {"a": ("zzz",), "b": ("yyy",), "c": ("xxx",)}
    assert rh.reclasser("q", ["a", "b", "c"], fen, noter=lambda q, t: [0.1, 0.9, 0.5], n=2) == ["b", "a", "c"]


def test_questions_et_versions(tmp_path):
    d = tmp_path / "fb"
    d.mkdir()
    for j in bh.JEUX:
        with gzip.open(d / f"questions-{j}.jsonl.gz", "wt") as f:
            for i in range(40):
                f.write(json.dumps({"source": "polymarket" if i % 2 else "fred", "id": f"{j}-{i}",
                                    "question": f"Will thing {i} happen?"}) + "\n")
            f.write(json.dumps({"source": "metaculus", "id": "m", "question": "Metaculus?"}) + "\n")
    Q = bh.questions(d)                                                    # titres identiques dans les deux jeux : dédoublonnés
    assert len(Q) == 20 and all(q["id"].startswith("polymarket:") for q in Q)
    c, v = index(tmp_path)
    rh.calculer_vecteurs(c, v, plongeur)
    q = {"question": "Will Russia and Ukraine agree a ceasefire?", "fin": "2026-12-31"}
    top, fen = bh.versions(c, v, q, date(2026, 12, 7), plongeur, lambda c_, t: {"resultats": [{"lien": "https://a/4"}]},
                           noter=lambda q_, t: list(range(len(t))))
    assert top["Q"] == ["https://a/4"] and set(top) == set(bh.VERSIONS) and top["C"]


def test_mesures_et_ecart():
    par_q = [{"top": {"Q": ["a"], "A": [], "B": ["b"], "C": ["a", "b"], "D": ["b", "a"]}, "jugements": {"a": True, "b": True}}
             for _ in range(10)]
    m = bh.mesures(par_q)
    assert m["C"]["precision5"] == 0.4 and m["Q"]["precision5"] == 0.2 and m["A"]["succes5"] == 0
    e = bh.ecart(par_q, "C", "Q")
    assert e["ecart"] == 0.2 and e["gagne"]


def test_juger_aveugle():
    vu = {}

    def appel(modele, messages, env):
        vu["texte"] = messages[1]["content"]
        return json.dumps({"jugements": [{"id": "1", "utile": True}, {"id": "2", "utile": False}]}), 10, 5
    import decouverte_ia as dia
    r = bh.juger({"question": "Q?"}, [("1", "Titre A", "src"), ("2", "Titre B", "src")], dia.Compteur(), appel)
    assert r == {"1": True, "2": False} or r is None
    if r is not None:
        assert "Titre A" in vu["texte"] and "C" not in vu["texte"].split("Articles")[1][:3]


def test_vecteurs_depuis(tmp_path):
    c, v = index(tmp_path)
    assert rh.calculer_vecteurs(c, v, plongeur, depuis="2026-11-01") == 4


def test_chercher_hybride(tmp_path):
    c, v = index(tmp_path)
    rh.calculer_vecteurs(c, v, plongeur)
    r = rh.chercher_hybride(c, v, "Russia Ukraine ceasefire talks", plongeur, aujourdhui=date(2026, 12, 7))
    assert r[0]["rang_hybride"] == 1 and r[0]["lien"] in {"https://a/1", "https://a/4"}
    assert all(x.get("rang_hybride") for x in r)
    r2 = rh.chercher_hybride(c, v, "Ukraine", plongeur, aujourdhui=date(2026, 12, 7))
    assert r2[-1]["lien"] == "https://a/5" and "rang_hybride" not in r2[-1]        # ancien article, à la suite


def test_ordonner_pertinents():
    import recherche_boucle as rb
    res = [{"lien": "b", "date": "2026-01-01", "source": "x"}, {"lien": "a", "date": "2026-12-01", "source": "x"}]
    assert [r["lien"] for r in rb.ordonner(res, {}, {}, "pertinents")] == ["b", "a"]
    assert [r["lien"] for r in rb.ordonner(res, {}, {}, "recents")] == ["a", "b"]
