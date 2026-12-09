import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))

import motscles_pages as mp  # noqa: E402
import recherche_index as ri  # noqa: E402


def index(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    lignes = [("https://a.fr/1", "Titre sans le sujet", "2026-10-01", "A", "flux"),
              ("https://a.fr/2", "Autre titre", "2026-10-02", "A", "flux"),
              ("https://b.org/1", "Hors champ, trop vieux", "2026-08-01", "B", "flux"),
              ("https://c.org/1", "Veille hors espace", "2026-10-01", "C", "veille")]
    c.executemany("INSERT INTO docs (lien, titre, date, source, genre) VALUES (?, ?, ?, ?, ?)", lignes)
    c.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
    c.commit()
    return c


def test_extraire_ecrit_mots_dans_index_separe(tmp_path):
    c = index(tmp_path)
    pages = {"https://a.fr/1": "kharkiv ; offensive", "https://a.fr/2": ""}
    res = mp.extraire(c, minutes=1, lire=lambda l: pages[l], ecart=0)
    assert res["vues_ce_passage"] == 2 and res["reste"] == 0 and res["sans_mots"] == 1
    assert c.execute("SELECT mots_page FROM docs WHERE lien='https://b.org/1'").fetchone()[0] is None
    fen = {"https://a.fr/1": 0, "https://a.fr/2": 0}
    assert mp.lexical_k(c, "Kharkiv offensive", fen) == ["https://a.fr/1"]
    # l'index de production ne voit pas les mots de la page
    assert c.execute("SELECT COUNT(*) FROM docs_fts WHERE docs_fts MATCH 'kharkiv'").fetchone()[0] == 0
    mp.retirer(c)
    assert c.execute("SELECT name FROM sqlite_master WHERE name='docs_fts_k'").fetchone() is None
    assert mp.comptes(c)["vus"] == 0


def test_criteres():
    def q(i, c_utile, ck_utile):
        return {"id": str(i), "top": {"C": ["c"], "CK": ["k"]}, "jugements": {"c": c_utile, "k": ck_utile}}
    par_q = [q(i, False, True) for i in range(12)] + [q(10 + i, False, False) for i in range(20)] + [q(99, True, False)]
    r = mp.criteres(par_q)
    assert len(r["questions_gagnees"]) == 12 and r["questions_perdues"] == ["99"]
    assert r["critere_2"] and r["critere_3"] and r["critere_1"] and r["verdict_etendre"]
    assert set(r["mesures"]) == {"C", "CK"}


def test_mots_cles_courts_et_longs():
    pytest.importorskip("yake")
    assert mp.mots_cles("trop court") == ""
    texte = ("La Banque centrale européenne a maintenu ses taux directeurs inchangés jeudi à Francfort. " * 5 +
             "La présidente Christine Lagarde a évoqué une inflation proche de la cible de deux pour cent.")
    m = mp.mots_cles(texte).split(" ; ")
    assert 0 < len(m) <= 25 and all(x == x.lower() for x in m)
