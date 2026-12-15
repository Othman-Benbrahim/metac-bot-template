from datetime import date

import banc_foule as bf


def test_extremiser():
    assert abs(bf.extremiser(0.5) - 0.5) < 1e-9
    assert bf.extremiser(0.7) > 0.7 and bf.extremiser(0.3) < 0.3
    assert bf.extremiser(0.999) == 0.99


def test_prevoir_et_mesure(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "DOSSIER", tmp_path)
    monkeypatch.setattr(bf, "PREV", tmp_path / "p.jsonl")
    monkeypatch.setattr(bf, "RES", tmp_path / "r.jsonl")
    Q = [{"plateforme": "manifold", "id": str(i), "titre": f"Will thing {i} happen?", "cree": "2026-12-15",
          "categorie": "BINARY", "cloture": "2026-12-20"} for i in range(3)]
    monkeypatch.setattr(bf.qe, "lire", lambda: Q)
    r = bf.prevoir(date(2026, 12, 15), lambda m, c: {"probabilite": 0.6}, lambda m, c: {"probabilite": 0.8},
                   ouvertes=lambda C: C)
    assert r["scellees"] == 3
    x = bf.bd._jsonl(tmp_path / "p.jsonl")[0]
    assert x["M"] == 0.7 and x["E"] > 0.7
    assert bf.prevoir(date(2026, 12, 15), lambda m, c: {"probabilite": 0.6}, lambda m, c: {},
                      ouvertes=lambda C: C)["scellees"] == 0                 # déjà scellées
    prev = [{"id": str(i), "scelle": "2026-12-15", "scelle_ms": 1000, "Q": 0.6, "G": 0.8, "M": 0.7,
             "E": bf.extremiser(0.7)} for i in range(260)]
    res = [{"id": str(i), "issue": 1, "resolution_ms": 5000} for i in range(260)]
    m = bf.mesurer(prev, res)
    assert m["controles"]["valides"] and m["test_3_foule"]["gagne"] and m["test_4_extremisation"]["gagne"]
    assert m["penchant_oui_Q"]["ecart"] < 0 and m["arrondi_Q"]["multiple_01"] == 1.0
    res[0]["resolution_ms"] = 500                       # résolue avant la prévision : contrôle 1 échoue
    m = bf.mesurer(prev, res)
    assert not m["controles"]["valides"] and "invalide" in m


def test_panne_de_modele_ne_scelle_rien(tmp_path, monkeypatch):
    import contextlib
    monkeypatch.setattr(bf, "DOSSIER", tmp_path)
    monkeypatch.setattr(bf, "PREV", tmp_path / "p.jsonl")
    Q = [{"plateforme": "manifold", "id": "9", "titre": "Will x happen?", "cree": "2026-12-15", "categorie": "BINARY",
          "cloture": "2026-12-20"}]
    monkeypatch.setattr(bf.qe, "lire", lambda: Q)

    class Panne:
        def __init__(self, *a):
            pass

        def __enter__(self):
            raise RuntimeError("pas de modèle")

        def __exit__(self, *a):
            return False
    import modeles_locaux
    import questions_possibles
    monkeypatch.setattr(modeles_locaux, "Serveur", Panne)
    monkeypatch.setattr(questions_possibles, "demander_local", lambda nom: (lambda m, c: {"probabilite": 0.5}, None))
    r = bf.prevoir(date(2026, 12, 15), ouvertes=lambda C: C)
    assert r["scellees"] == 0 and r["erreurs"] and not (tmp_path / "p.jsonl").exists()
