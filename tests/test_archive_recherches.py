"""2026-12-05 : la recherche gelée des bancs est archivée sur Hugging Face et rapatriée avant chaque banc."""
import sys
import types
from pathlib import Path

import archiver_captures as ac


class Api:
    token = "t"

    def __init__(self, prive=True, fichiers=()):
        self.prive, self.fichiers, self.envois = prive, set(fichiers), []

    def whoami(self):
        return {"name": "moi"}

    def repo_info(self, depot, repo_type):
        return types.SimpleNamespace(private=self.prive)

    def create_repo(self, *a, **k):
        pass

    def list_repo_files(self, depot, repo_type):
        return sorted(self.fichiers)

    def upload_folder(self, **k):
        self.envois.append(k)


def test_restaurer_ne_rapatrie_que_les_manquants(tmp_path, monkeypatch):
    src = tmp_path / "hf"
    src.mkdir()
    (src / "b.txt").write_text("B", encoding="utf-8")
    faux = types.ModuleType("huggingface_hub")
    faux.hf_hub_download = lambda depot, f, repo_type, token: str(src / f.split("/", 1)[1])
    monkeypatch.setitem(sys.modules, "huggingface_hub", faux)
    d = tmp_path / "cache"
    d.mkdir()
    (d / "a.txt").write_text("A", encoding="utf-8")
    api = Api(fichiers={"jugement/a.txt", "jugement/b.txt", "recherches/c.txt", "LISEZMOI.md"})
    assert ac.restaurer(api, "alphabet-captures", d, "jugement") == 1
    assert (d / "b.txt").read_text(encoding="utf-8") == "B" and not (d / "c.txt").exists()


def test_rien_vers_ou_depuis_un_depot_public(tmp_path):
    import pytest
    with pytest.raises(RuntimeError):
        ac.restaurer(Api(prive=False), "x", tmp_path, "jugement")
    (tmp_path / "a.txt").write_text("A", encoding="utf-8")
    api = Api()
    assert ac.archiver(api, "x", tmp_path, "jugement") == 1
    assert api.envois[0]["path_in_repo"] == "jugement"
