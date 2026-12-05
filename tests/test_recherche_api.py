"""2026-12-05 : index et service de la page de recherche."""
import time

import recherche_index as ri


def test_index_sans_doublon_et_recherche(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs = [{"lien": "https://a.org/1", "titre": "Drones ukrainiens en mer Noire", "date": "2026-12-01", "source": "A"},
            {"lien": "https://a.org/1", "titre": "doublon", "source": "A"},
            {"lien": "ftp://x", "titre": "refusé"},
            {"lien": "https://b.org/2", "titre": "Élections au Japon", "date": "2026-12-02", "source": "B"}]
    assert ri.ajouter(c, docs) == 2
    assert [r["lien"] for r in ri.chercher(c, "drones")] == ["https://a.org/1"]
    assert ri.chercher(c, "elections")[0]["lien"] == "https://b.org/2"          # accents ignorés
    assert ri.chercher(c, '" OR 1=1 --') == []                                    # pas de syntaxe FTS injectée
    assert ri.chercher(c, "A") == []                                              # le nom de la source ne compte pas
    ri.ajouter(c, [{"lien": "https://c.org/3", "titre": "Drones au Japon", "date": "2026-12-05", "source": "C"}])
    assert [r["lien"] for r in ri.chercher(c, "drones")] == ["https://c.org/3", "https://a.org/1"]   # récents d'abord


def test_cle_et_limite():
    import importlib, sys
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    assert api.cle_ok("abc", "abc") and not api.cle_ok("abd", "abc") and not api.cle_ok("", "") and not api.cle_ok("x", None)
    t = time.monotonic()
    assert not any(api.trop("9.9.9.9", t) for _ in range(api.PAR_MINUTE))
    assert api.trop("9.9.9.9", t) and not api.trop("9.9.9.9", t + 61)
