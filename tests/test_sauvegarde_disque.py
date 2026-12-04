"""Sauvegarde Hugging Face et relevé disque du serveur (2026-12-04), hors ligne."""
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def charger(nom):
    spec = importlib.util.spec_from_file_location(nom, Path("serveur") / f"{nom}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_releve_disque():
    d = charger("disque").releve()
    assert 0 <= d["part_utilisee"] <= 1 and d["total_octets"] > 0 and isinstance(d["alerte"], bool)


def test_sauvegarde_sans_configuration(tmp_path, monkeypatch):
    s = charger("sauvegarde_hf")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("HF_SAUVEGARDE", raising=False)
    assert s.principal() == 0
    assert json.loads((tmp_path / "registre" / "sauvegarde-hf.json").read_text())["etat"] == "non configurée"


def test_sauvegarde_refuse_un_depot_public(tmp_path, monkeypatch):
    s = charger("sauvegarde_hf")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HF_TOKEN", "t")
    monkeypatch.setenv("HF_SAUVEGARDE", "x/y")
    import huggingface_hub
    envois = []

    class Api:
        def __init__(self, token):
            pass

        def repo_info(self, *a, **k):
            return type("I", (), {"private": False})()

        def upload_folder(self, **k):
            envois.append(k)
    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    assert s.principal() == 1 and not envois
    assert json.loads((tmp_path / "registre" / "sauvegarde-hf.json").read_text())["raison"] == "dépôt non privé"


def test_journaux_masques(tmp_path, monkeypatch):
    s = charger("sauvegarde_hf")
    base = tmp_path / "alphabet"
    (base / "secrets").mkdir(parents=True)
    (base / "secrets" / "env").write_text("export CLE='super-secret-123'\nexport COURT=ab\n")
    (base / "journaux").mkdir()
    (base / "journaux" / "t.log").write_text("appel avec super-secret-123 et ab\n")
    monkeypatch.setattr(s, "BASE", base)
    monkeypatch.setitem(s.SERVEUR, "journaux", base / "journaux")
    out = s.journaux_masques(tmp_path / "copie")
    t = (out / "t.log").read_text()
    assert "super-secret-123" not in t and "[masqué]" in t and " ab" in t


def test_exclusions_ne_retirent_pas_les_donnees():
    s = charger("sauvegarde_hf")
    import fnmatch
    for f in ("ecosystemes/environnement-dechets.yaml", "briefs/2026-12-01/pentagone-envisage.md", "registre/x.json"):
        assert not any(fnmatch.fnmatch(f, p) for p in s.EXCLUS), f
    assert any(fnmatch.fnmatch("env", p) for p in s.EXCLUS)


def test_ligne_serveur_de_la_sante(tmp_path, monkeypatch):
    import sante_collectes as sc
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre").mkdir()
    t = datetime(2026, 12, 10, tzinfo=timezone.utc)
    (tmp_path / "registre" / "serveur-disque.json").write_text(json.dumps({"part_utilisee": 0.2, "alerte": False}))
    (tmp_path / "registre" / "sauvegarde-hf.json").write_text(json.dumps({"etat": "ok", "date": "2026-12-05T04:23Z"}))
    r = sc.serveur(t)
    assert r["alerte"] and r["sauvegarde_age_jours"] > 3                         # sauvegarde trop ancienne
    (tmp_path / "registre" / "sauvegarde-hf.json").write_text(json.dumps({"etat": "ok", "date": "2026-12-09T04:23Z"}))
    assert not sc.serveur(t)["alerte"]
