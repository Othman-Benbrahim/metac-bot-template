"""Modèles locaux du serveur (tout local, décision de l'auteur du 2026-12-13)."""
import pytest

import decouverte_ia as dia
import modeles_locaux as ml


def test_deux_familles_et_ports():
    assert "Qwen3" in ml.MODELES["ecrivain"][1] and "gemma" in ml.MODELES["relecteur"][1]
    assert ml.MODELES["ecrivain"][1].endswith("Q4_0.gguf") and ml.port("ecrivain") != ml.port("relecteur")
    assert ml.env_local("relecteur", {})["DECOUVERTE_MODELES"] == "local/relecteur"
    assert dia.ordre_modeles({"DECOUVERTE_MODELES": "local/ecrivain"}) == ["local/ecrivain"]


def test_echec_alerte_et_efface(monkeypatch, tmp_path):
    vus = []
    monkeypatch.setattr(ml, "alerter", vus.append)
    monkeypatch.setattr(ml, "LLAMA", tmp_path / "absent")
    s = ml.Serveur("relecteur")
    s.fichier = tmp_path / "modele.gguf"
    s.fichier.write_text("x")
    with pytest.raises(RuntimeError):
        with s:
            pass
    assert vus and "relecteur" in vus[0] and not s.fichier.exists()


def test_appel_local_par_litellm(monkeypatch):
    import types

    import litellm
    vu = {}

    def faux(model, messages, **kw):
        vu.update(model=model, **kw)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content='{"a":1}'))],
                                     usage=None)
    monkeypatch.setattr(litellm, "completion", faux)
    t, _, _ = dia._appel_litellm("local/ecrivain", [{"role": "user", "content": "x"}], {})
    assert t == '{"a":1}' and vu["model"] == "openai/ecrivain" and vu["base_url"].endswith(f":{ml.port('ecrivain')}/v1")
    assert vu["timeout"] == 900


def test_serveur_mort_au_demarrage(monkeypatch, tmp_path):
    import subprocess

    class Proc:
        def poll(self):
            return 1

        def terminate(self):
            pass

        def wait(self, *a):
            return 1
    monkeypatch.setattr(ml, "alerter", lambda m: None)
    monkeypatch.setattr(ml, "LLAMA", tmp_path / "llama")
    (tmp_path / "llama").write_text("")
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: Proc())
    s = ml.Serveur("ecrivain")
    s.fichier = tmp_path / "m.gguf"
    s.fichier.write_text("x")
    with pytest.raises(RuntimeError, match="arrêté au démarrage"):
        s.__enter__()
    assert not s.fichier.exists()


def test_banc_dossiers_survit_sans_modele(tmp_path, monkeypatch):
    import banc_dossiers as bd
    monkeypatch.setattr(bd, "DOSSIER", tmp_path)
    monkeypatch.setattr(bd, "PREV", tmp_path / "p.jsonl")
    (tmp_path / "p.jsonl").write_text('{"id": "1"}\n{"id": "2", "tronq', encoding="utf-8")
    assert [x["id"] for x in bd._jsonl(tmp_path / "p.jsonl")] == ["1"]
    monkeypatch.setattr(bd.dp, "etat_avant", lambda jour: {"d": {"id": "d", "mots": ["Brent"], "date": "2026-12-13"}})
    monkeypatch.setattr(bd.qe, "lire", lambda: [{"plateforme": "manifold", "id": "9", "titre": "Will Brent rise?",
                                                 "cree": "2026-12-15", "categorie": "BINARY"}])

    class Rate:
        def __init__(self, *a):
            pass

        def __enter__(self):
            raise RuntimeError("pas de modèle")

        def __exit__(self, *a):
            return False
    import modeles_locaux
    monkeypatch.setattr(modeles_locaux, "Serveur", Rate)
    r = bd.prevoir(__import__("datetime").date(2026, 12, 16))
    assert r["scellees"] == 0 and "pas de modèle" in r["erreur"]


def test_appel_passerelle_qwen(monkeypatch):
    import types

    import litellm
    vu = {}

    def faux(model, messages, **kw):
        vu.update(model=model, **kw)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="{}"))], usage=None)
    monkeypatch.setattr(litellm, "completion", faux)
    dia._appel_litellm("passerelle/qwen3.8:27b", [], {"ALPHABET_API_BASE": "https://p.example/v1", "FANTASY_API_KEY": "k"})
    assert vu["model"] == "openai/qwen3.8:27b" and vu["base_url"] == "https://p.example/v1" and vu["api_key"] == "k"
