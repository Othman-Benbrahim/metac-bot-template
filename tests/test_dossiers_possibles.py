"""Dossiers prêts, taux de base et banc (preenregistrements/dossiers-possibles.md, validé le 2026-12-13 à 16 h 43)."""
from datetime import date, timedelta

import banc_dossiers as bd
import dossiers_possibles as dp

AUJ = date(2026, 12, 13)


def _serie(n=150, f=lambda i: 100.0 + i):
    debut = AUJ - timedelta(days=AUJ.weekday() + 1 + 7 * (n - 1))
    return [((debut + timedelta(days=7 * i)).isoformat(), f(i)) for i in range(n)]


def test_resume_serie_et_dossier():
    s = dp.resume_serie("fred:X", _serie(), AUJ)
    assert s["pas"] == "semaine" and len(s["dernieres"]) == 12 and s["max_2ans"] == 249.0 and s["min_2ans"] == 146.0
    p = {"id": "seuil:t:a", "mecanisme": "seuil", "nom": "Pétrole", "mots": ["oil"], "compartiment": "t:a", "pourquoi": "saut"}
    d = dp.dossier(p, [{"date": "2026-12-12", "titre": "Oil jumps", "lien": "https://x"}], {"t:a": ("fred:X", _serie())}, AUJ)
    assert d["serie"]["adaptateur"] == "fred:X" and d["articles"][0]["titre"] == "Oil jumps" and d["date"] == "2026-12-13"
    t = dp.texte(d)
    assert "Series fred:X" in t and "Oil jumps" in t


def test_mettre_a_jour_garde_30_jours():
    D = {"vieux": {"id": "vieux", "date": "2026-11-01"}, "recent": {"id": "recent", "date": "2026-12-10"}}
    D = dp.mettre_a_jour(D, {"possibles": [{"id": "n", "mots": ["x"], "mecanisme": "attention", "nom": "N"}]}, {}, {}, AUJ)
    assert set(D) == {"recent", "n"}


def test_trouver_mots_puis_recence_et_pas_d_avenir():
    D = {"a": {"id": "a", "mots": ["OPEC"], "date": "2026-12-10"},
         "b": {"id": "b", "mots": ["OPEC", "oil"], "date": "2026-12-01"},
         "c": {"id": "c", "mots": ["OPEC"], "date": "2026-12-12"},
         "d": {"id": "d", "mots": ["OPEC"], "date": "2026-12-14"},
         "e": {"id": "e", "mots": ["wheat"], "date": "2026-12-12"}}
    T = dp.trouver("Will OPEC cut oil output?", D, avant="2026-12-13")
    assert [d["id"] for d in T] == ["b", "c", "a"]


def test_seuil_du_titre():
    assert dp.seuil_du_titre("Will Brent close above $100 by March?") == (100.0, "+")
    assert dp.seuil_du_titre("Will US unemployment fall below 4.1%?") == (4.1, "-")
    assert dp.seuil_du_titre("Will Bitcoin exceed 150k?") == (150000.0, "+")
    assert dp.seuil_du_titre("Will GDP be more than 2.5 trillion?") == (2.5e12, "+")
    assert dp.seuil_du_titre("Will Iran test a missile?") is None


def test_taux_de_base_et_plausible():
    s = _serie(f=lambda i: 100.0 + (i % 2))               # oscille entre 100 et 101
    r = dp.taux_de_base(s, 100.5, "+", 7, AUJ)
    assert 0.3 < r["probabilite"] < 0.7 and r["periodes_horizon"] == 1
    assert dp.taux_de_base(s, 1000, "+", 7, AUJ)["probabilite"] < 0.02
    assert dp.taux_de_base(s, 1000, "-", 7, AUJ)["probabilite"] > 0.98
    assert dp.taux_de_base(_serie(n=10), 1, "+", 7, AUJ) is None
    sr = {"min_2ans": 90, "max_2ans": 110}
    assert dp.plausible(100, sr) and dp.plausible(200, sr) and not dp.plausible(5, sr) and not dp.plausible(500, sr)


# ------------------------------------------------------------------ banc
def _D():
    return {"seuil:t:a": {"id": "seuil:t:a", "mots": ["Brent"], "date": "2026-12-13", "nom": "Pétrole", "mecanisme": "seuil",
                          "serie": {"adaptateur": "fred:B", "pas": "semaine", "dernieres": [["2026-S49", 100.0]],
                                    "min_2ans": 60.0, "max_2ans": 120.0}}}


def test_candidates_filtres():
    ext = [{"plateforme": "manifold", "id": "1", "titre": "Will Brent close above 100?", "cree": "2026-12-15",
            "categorie": "BINARY", "cloture": "2027-01-15"},
           {"plateforme": "manifold", "id": "2", "titre": "Will Brent close above 100?", "cree": "2026-12-13",
            "categorie": "BINARY"},                                         # avant le début du banc et avant le dossier
           {"plateforme": "manifold", "id": "3", "titre": "Brent: which range?", "cree": "2026-12-15",
            "categorie": "MULTIPLE_CHOICE"},
           {"plateforme": "polymarket", "id": "4", "titre": "Will Brent hit 100?", "cree": "2026-12-15", "categorie": ""},
           {"plateforme": "manifold", "id": "5", "titre": "Will wheat rise?", "cree": "2026-12-15", "categorie": "BINARY"},
           {"plateforme": "manifold", "id": "6", "titre": "Will Brent close above 100?", "cree": "2026-12-15",
            "categorie": "BINARY"}]
    C = bd.candidates(ext, {"6"}, _D(), date(2026, 12, 16))
    assert [q["id"] for q, _ in C] == ["1"]
    assert bd.candidates(ext, set(), _D(), date(2026, 12, 25)) == []       # plus de 3 jours : trop tard


def test_consigne_sans_cote_et_lecture():
    q = {"titre": "Will Brent close above 100?", "cloture": "2027-01-15"}
    a, b = bd.consigne(q, AUJ), bd.consigne(q, AUJ, list(_D().values()))
    assert "Prepared files" not in a[1]["content"] and "Prepared files" in b[1]["content"]
    assert bd.lire_probabilite({"probabilite": 0.3}) == 0.3 and bd.lire_probabilite({"probabilite": 1}) == 0.99
    assert bd.lire_probabilite({"probabilite": "x"}) is None and bd.lire_probabilite(None) is None
    assert bd.lire_probabilite({"probabilite": 7}) is None


def test_bras_c():
    q = {"titre": "Will Brent close above 100?", "cloture": "2026-12-20"}
    c = bd.bras_c(q, list(_D().values()), AUJ, lire=lambda a: _serie(f=lambda i: 99.0 + (i % 3)))
    assert c and c["serie"] == "fred:B" and c["seuil"] == 100.0 and 0 < c["probabilite"] < 1
    assert bd.bras_c({"titre": "Will Brent close above 5?"}, list(_D().values()), AUJ, lire=lambda a: _serie()) is None
    assert bd.bras_c({"titre": "Will Brent rise?"}, list(_D().values()), AUJ) is None


def test_prevoir_scelle(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "DOSSIER", tmp_path)
    monkeypatch.setattr(bd, "PREV", tmp_path / "p.jsonl")
    monkeypatch.setattr(bd.dp, "etat_avant", lambda jour: _D())
    monkeypatch.setattr(bd.qe, "lire", lambda: [{"plateforme": "manifold", "id": "1", "titre": "Will Brent close above 100?",
                                                 "cree": "2026-12-15", "categorie": "BINARY", "cloture": "2026-12-30"}])
    vus = []

    def dem(m, c):
        vus.append(m[1]["content"])
        return {"probabilite": 0.4 if len(vus) == 1 else 0.6}
    r = bd.prevoir(date(2026, 12, 16), dem, None, lire=lambda a: _serie(f=lambda i: 99.0 + (i % 3)))
    assert r["scellees"] == 1 and len(vus) == 2
    x = bd._jsonl(tmp_path / "p.jsonl")[0]
    assert x["A"] == 0.4 and x["B"] == 0.6 and x["C"] is not None and x["dossiers"] == ["seuil:t:a"]
    assert bd.prevoir(date(2026, 12, 16), dem, None)["scellees"] == 0        # déjà scellée


def test_issue_et_mesure():
    assert bd.issue({"isResolved": True, "resolution": "YES", "probability": 0.9}) == 1
    assert bd.issue({"isResolved": True, "resolution": "CANCEL"}) is None and bd.issue({"isResolved": False}) is None
    prev = [{"id": str(i), "A": 0.5, "B": 0.9, "C": 0.8 if i < 60 else None} for i in range(260)]
    res = [{"id": str(i), "issue": 1} for i in range(260)]
    m = bd.mesurer(prev, res)
    assert m["verdict_1"]["B_gagne"] and m["verdict_2"]["C_gagne"] and m["verdict_2"]["n"] == 60
    assert bd.mesurer(prev[:120], res)["verdict_1"]["pret"] is False      # 250 questions depuis le 15/12


def test_angles_morts_decouverte():
    import decouverte_sources as ds
    L = {"possibles": [{"nom": "Gaz", "tournures": ["Le gaz ?"], "articles_17j": 1, "mots": ["gas"], "jusquau": "2027-01-01",
                        "source_resolution": "ENTSOG"},
                       {"nom": "Fed", "tournures": ["La Fed ?"], "articles_17j": 40, "mots": ["Fed"]},
                       {"nom": "Inconnu", "articles_17j": None, "mots": []}]}
    A = ds.angles_morts(L, {})
    assert len(A) == 1 and A[0]["titre"] == "Gaz — Le gaz ?" and A[0]["sources"] == ["ENTSOG"]


def test_etat_avant_lit_un_jour_anterieur(tmp_path):
    import json

    import dossiers_possibles as dp
    for j, n in (("2026-12-13", 1), ("2026-12-14", 2), ("2026-12-15", 3)):
        (tmp_path / f"{j}.json").write_text(json.dumps({"x": {"date": j, "n": n}}))
    assert dp.etat_avant("2026-12-15", tmp_path)["x"]["n"] == 2      # strictement avant
    assert dp.etat_avant("2026-12-13", tmp_path) == {}
    assert dp.etat_avant("2026-12-20", tmp_path)["x"]["n"] == 3
