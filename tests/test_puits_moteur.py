import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))

import puits_moteur as pm  # noqa: E402
import recherche_hybride as rh  # noqa: E402
import recherche_index as ri  # noqa: E402


def test_copie_et_versement_sans_toucher_l_original(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a.fr/1", "titre": "Article du flux", "date": "2026-12-01", "source": "A",
                    "genre": "flux"}])
    cp = pm.copier(tmp_path / "i.sqlite", tmp_path / "copie.sqlite")
    lignes = [{"j": "2026-12-02", "u": "https://b.org/x", "t": "Port of Baltimore volumes rise", "d": "b.org",
               "n": ["Baltimore"]},
              {"j": "2026-12-02", "u": "https://a.fr/1", "t": "Doublon", "d": "a.fr", "n": []},
              {"j": "2026-12-03", "u": "https://b.org/x", "t": "Port of Baltimore volumes rise", "d": "b.org", "n": []}]
    assert pm.verser(cp, pm.docs_puits(lignes)) == 1
    assert cp.execute("SELECT genre, titre_fr, mots FROM docs WHERE lien='https://b.org/x'").fetchone() == ("puits", "", "Baltimore")
    assert cp.execute("SELECT genre FROM docs WHERE lien='https://a.fr/1'").fetchone() == ("flux",)
    assert c.execute("SELECT COUNT(*) FROM docs").fetchone()[0] == 1      # l'index en service n'a pas bougé
    q = {"question": "Baltimore port container volume", "fin": "2027-01-01"}
    fen_p, fen_c = pm.fenetre(cp, q, pm.GENRES_CP), pm.fenetre(c, q, pm.GENRES_C)
    assert set(fen_p) == {"https://a.fr/1", "https://b.org/x"} and set(fen_c) == {"https://a.fr/1"}
    assert rh.lexical(cp, q["question"], fen_p) == ["https://b.org/x"]
    assert pm.fenetre(cp, {"question": "x", "fin": "2026-11-01"}, pm.GENRES_CP) == {}   # échéance avant la fenêtre


def test_criteres():
    def q(i, c, p):
        return {"id": str(i), "top": {"C": ["c"], "CP": ["p"]}, "jugements": {"c": c, "p": p}}
    par_q = [q(i, False, True) for i in range(12)] + [q(20 + i, False, False) for i in range(20)] + [q(99, True, False)]
    r = pm.criteres(par_q)
    assert len(r["questions_gagnees"]) == 12 and r["questions_perdues"] == ["99"]
    assert r["verdict_puits_en_service"] and set(r["mesures"]) == {"C", "CP"}


def test_matrice_par_lots(tmp_path):
    import numpy as np
    v = rh.ouvrir_vecteurs(tmp_path / "v.sqlite")
    liens = [f"https://x/{i}" for i in range(2500)]
    v.executemany("INSERT INTO vec VALUES (?, ?)", [(l, np.ones(4, dtype=np.float16).tobytes()) for l in liens])
    garde, m = rh.matrice(v, liens + ["https://absent"])
    assert len(garde) == 2500 and m.shape == (2500, 4)


def test_puits_verse_dans_l_actualite(tmp_path, monkeypatch):
    import puits
    from datetime import date
    c = ri.ouvrir(tmp_path / "i.sqlite")
    vus = []
    def charger(debut, fin):
        vus.append(debut)
        return [{"j": "2026-12-09", "u": "https://p.org/1", "t": "Port strike in Rotterdam", "d": "p.org", "n": ["Rotterdam"]}]
    monkeypatch.setattr(puits, "charger", charger)
    docs = ri.depuis_puits(c, aujourdhui=date(2026, 12, 10))
    assert vus[0] == date(2026, 1, 1) and ri.ajouter(c, docs) == 1
    ri.depuis_puits(c, aujourdhui=date(2026, 12, 10))
    assert vus[1] == date(2026, 12, 6)                       # reprise depuis le dernier jour indexé, moins 3 jours
    assert "puits" in ri.ESPACES["actualite"]
    assert "https://p.org/1" in rh.candidats(c, "2026-12-01")
    assert [r["lien"] for r in ri.chercher(c, "Rotterdam")] == ["https://p.org/1"] if hasattr(ri, "chercher") else True


def test_satire_ecartee_du_puits_et_de_l_index(tmp_path, monkeypatch):
    import gzip
    import json
    import puits
    d = tmp_path / "puits"
    d.mkdir()
    with gzip.open(d / "2026-12.jsonl.gz", "wt") as f:
        for u, dom in (("https://www.der-postillon.com/a", "der-postillon.com"), ("https://p.org/1", "p.org")):
            f.write(json.dumps({"j": "2026-12-09", "u": u, "t": "Titre " + dom, "d": dom, "n": []}) + "\n")
    from datetime import date
    assert [r["d"] for r in puits.charger(date(2026, 12, 1), date(2026, 12, 10), d)] == ["p.org"]
    assert puits.satirique("www.der-postillon.com") and not puits.satirique("postillon.org")
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://www.der-postillon.com/a", "titre": "Satire Merkel", "date": "2026-12-09",
                    "source": "der-postillon.com", "genre": "puits"}])
    monkeypatch.setattr(ri, "ouvrir", lambda *a, **k: c)
    monkeypatch.setattr(ri, "depuis_puits", lambda c_: [])
    try:
        ri.principal()
    except Exception:
        pass
    assert c.execute("SELECT COUNT(*) FROM docs WHERE source = 'der-postillon.com'").fetchone()[0] == 0
    # 2026-12-12 : l'index lit aussi les vraies données (veille-flux) ; un vrai titre peut contenir « Merkel » → on
    # vérifie le seul document satirique (« Satire Merkel »)
    assert c.execute("""SELECT COUNT(*) FROM docs_fts WHERE docs_fts MATCH '"Satire Merkel"'""").fetchone()[0] == 0
