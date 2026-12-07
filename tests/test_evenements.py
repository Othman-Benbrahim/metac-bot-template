import json

import numpy as np
import pytest

import evenements as ev


def r(lien, titre, d="2026-12-07"):
    return {"lien": lien, "titre": titre, "date": d}


def unit(*x):
    v = np.asarray(x, dtype=np.float32)
    return v / np.linalg.norm(v)


def test_mots_et_reprise():
    a = ev.mots("ECB holds interest rates steady as inflation cools - Reuters")
    b = ev.mots("ECB holds interest rates steady as inflation cools | Le Monde")
    c = ev.mots("La BCE maintient ses taux directeurs")
    assert "reuters" not in a and a == b
    assert ev.reprise(a, b) and not ev.reprise(a, c)
    assert ev.mots("Élection présidentielle à Bruxelles") == frozenset({"election", "presidentielle", "bruxelles"})


def test_independantes():
    M = [r("https://www.reuters.com/a", "ECB holds interest rates steady as inflation cools"),
         r("https://yahoo.com/b", "ECB holds interest rates steady as inflation cools"),
         r("https://ft.com/c", "Lagarde signals patience after rate pause in Frankfurt"),
         r("https://reuters.com/d", "Euro zone bond yields slip after central bank meeting")]
    # la reprise de Yahoo ne compte pas ; deux articles différents de Reuters = un seul site
    assert ev.independantes(M) == 2


def test_regrouper_reprises_sans_seuil():
    R = [r("https://a.com/1", "ECB holds interest rates steady as inflation cools"),
         r("https://b.com/2", "Ukraine and Russia exchange prisoners near border"),
         r("https://c.com/3", "ECB holds interest rates steady as inflation cools, says Lagarde")]
    assert ev.regrouper(R) == [[0, 2], [1]]


def test_regrouper_evenements():
    R = [r("https://a.com/1", "ECB holds interest rates steady"),
         r("https://b.com/2", "Lagarde keeps ECB rates unchanged"),
         r("https://c.com/3", "ECB rate decision analysis", "2026-12-01"),       # trop loin dans le temps
         r("https://d.com/4", "Lagarde visits Kyiv")]                           # mot commun mais sens éloigné
    V = {"https://a.com/1": unit(1, 0.1, 0), "https://b.com/2": unit(1, 0.2, 0), "https://c.com/3": unit(1, 0.1, 0),
         "https://d.com/4": unit(0, 1, 1)}
    assert ev.regrouper(R, V, None) == [[0], [1], [2], [3]]
    assert ev.regrouper(R, V, 0.9) == [[0, 1], [2], [3]]


def test_annoter():
    R = [r("https://a.com/1", "ECB holds interest rates steady as inflation cools"),
         r("https://b.com/2", "Ukraine and Russia exchange prisoners near border"),
         r("https://c.com/3", "ECB holds interest rates steady as inflation cools")]
    ev.annoter(R)
    assert [(x["evenement"], x["tete"], x["n_groupe"], x["independantes"], x["reprise"]) for x in R] == \
        [(0, True, 2, 1, False), (1, True, 1, 1, False), (0, False, 2, 1, True)]


def test_seuil_actuel(tmp_path):
    f = tmp_path / "s.json"
    assert ev.seuil_actuel(f) is None
    f.write_text(json.dumps({"seuil": None}))
    assert ev.seuil_actuel(f) is None
    f.write_text(json.dumps({"seuil": 0.8}))
    assert ev.seuil_actuel(f) == 0.8


def test_choisir_seuil():
    P = [{"n": i, "cos": c} for i, c in enumerate([0.66, 0.68, 0.72, 0.74, 0.78, 0.79, 0.82, 0.83, 0.86, 0.88, 0.91, 0.95])]
    #            0.66 0.68 0.72 0.74 0.78 0.79 0.82 0.83 0.86 0.88 0.91 0.95
    rep = "NNNONOOO?OOO"
    out = ev.choisir_seuil(P, rep)
    # ≥ 0.75 : O,N? → 0.78 N? : réponses N(0.78) O(0.79) O O ?(retiré) O O O → 6/7 = 0,857 ≥ 0,8 ; ≥ 0.70 : 7/9 < 0,8
    assert out["seuil"] == 0.75 and out["paires_au_dessus"] == 7
    assert ev.choisir_seuil(P, "N" * 12)["seuil"] is None
    with pytest.raises(ValueError):
        ev.choisir_seuil(P, "OO")


def test_tirer_paires():
    docs, vec = {}, {}
    rng = np.random.default_rng(0)
    base = rng.normal(size=8)
    for i in range(60):
        l = f"https://site{i % 6}.com/{i}"
        mots_ = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]
        docs[l] = (f"Central {mots_[i % 10]} {mots_[(i // 10) % 10]}x{i} kilo{i} lima{i}", "2026-12-0" + str(1 + i % 2))
        vec[l] = (base + rng.normal(scale=0.6, size=8)).astype(np.float32)
        vec[l] /= np.linalg.norm(vec[l])
    P = ev.tirer_paires(docs, vec)
    assert P and len(P) <= 30 and sorted(p["n"] for p in P) == list(range(1, len(P) + 1))
    for p in P:
        assert ev.domaine(p["lien_a"]) != ev.domaine(p["lien_b"]) and p["cos"] >= 0.65
        assert sum(1 for q in P if q["tranche"] == p["tranche"]) <= 5
    assert ev.tirer_paires(docs, vec) == P        # même graine, même tirage
