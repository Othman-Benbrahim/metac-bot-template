"""Cache des CSV du registre (profilage du 2026-12-13)."""
import os

import pytest

import adaptateurs as ad


def test_cache_relu_si_le_fichier_change_et_lignes_en_lecture_seule(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    L1 = ad._csv(tmp_path, "x.csv")
    assert [dict(r) for r in L1] == [{"a": "1", "b": "2"}]
    L1.append("liste modifiée")                                   # la liste rendue est une copie
    assert len(ad._csv(tmp_path, "x.csv")) == 1
    with pytest.raises(TypeError):
        L1[0]["a"] = "9"                                          # une ligne ne peut pas être modifiée
    f.write_text("a,b\n3,4\n5,6\n", encoding="utf-8")
    os.utime(f, ns=(1, 1))
    assert [r["a"] for r in ad._csv(tmp_path, "x.csv")] == ["3", "5"]
    assert ad._csv(tmp_path, "absent.csv") == []


def test_limite_en_octets(tmp_path, monkeypatch):
    monkeypatch.setattr(ad, "_CACHE_CSV", {})
    monkeypatch.setattr(ad, "MAX_OCTETS_CSV", 30)
    for n in ("a", "b", "c"):
        (tmp_path / f"{n}.csv").write_text("x\n" + "1\n" * 5, encoding="utf-8")   # 12 octets
        ad._csv(tmp_path, f"{n}.csv")
    assert len(ad._CACHE_CSV) == 2 and sum(v[0][3] for v in ad._CACHE_CSV.values()) <= 30
    monkeypatch.setattr(ad, "MAX_OCTETS_CSV", 0)
    monkeypatch.setattr(ad, "_CACHE_CSV", {})
    ad._csv(tmp_path, "a.csv")
    assert ad._CACHE_CSV == {}
