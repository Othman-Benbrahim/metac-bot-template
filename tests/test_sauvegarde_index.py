import gzip
import importlib
import sqlite3
import sys

sys.path.insert(0, "serveur")
sv = importlib.import_module("sauvegarde_hf")


def test_copie_index(tmp_path):
    src = tmp_path / "index.sqlite"
    c = sqlite3.connect(src)
    c.execute("CREATE TABLE docs (lien TEXT, titre TEXT)")
    c.execute("INSERT INTO docs VALUES ('https://a', 'Titre')")
    c.commit()
    f = sv.copie_index(tmp_path / "out" / "index.sqlite.gz", src) if (tmp_path / "out").mkdir() is None else None
    assert f.exists() and not (tmp_path / "out" / "index.sqlite").exists()
    brut = tmp_path / "restaure.sqlite"
    brut.write_bytes(gzip.open(f).read())
    assert sqlite3.connect(brut).execute("SELECT titre FROM docs").fetchone() == ("Titre",)
    assert sv.copie_index(tmp_path / "x.gz", tmp_path / "absent.sqlite") is None
