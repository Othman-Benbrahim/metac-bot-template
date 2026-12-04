"""Contrôle de santé des collectes : états absent, vide, retard, partiel, ok ; collectes du bot en tête."""
from datetime import datetime, timedelta, timezone

import sante_collectes as sc


def _monter(tmp_path, monkeypatch, ages: dict[str, float]):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre").mkdir()
    (tmp_path / "registre" / "fred.csv").write_text("jour,serie,valeur\n2026-12-01,X,1\n")
    (tmp_path / "registre" / "vieux.csv").write_text("a,b\n1,2\n")
    (tmp_path / "registre" / "vide.csv").write_text("a,b\n")
    (tmp_path / "registre" / "ev.csv").write_text("releve,code\n")
    (tmp_path / "registre" / "ev-releves.txt").write_text("2026-12-04T00:00Z\n")
    maintenant = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(sc, "dernier_commit", lambda c: maintenant - timedelta(days=ages.get(c, 0.1)))
    monkeypatch.setattr(sc, "collectes", lambda: [
        {"nom": "fred", "lieu": "github", "rythme_jours": 1.0, "fichiers": ["registre/fred.csv"]},
        {"nom": "vieille", "lieu": "serveur", "rythme_jours": 1.0, "fichiers": ["registre/vieux.csv"]},
        {"nom": "muette", "lieu": "github", "rythme_jours": 7.0, "fichiers": ["registre/absent.csv"]},
        {"nom": "creuse", "lieu": "github", "rythme_jours": 1.0, "fichiers": ["registre/vide.csv"]},
        {"nom": "evenements", "lieu": "serveur", "rythme_jours": 0.125,
         "fichiers": ["registre/ev.csv", "registre/ev-releves.txt"]},
        {"nom": "mixte", "lieu": "github", "rythme_jours": 1.0, "fichiers": ["registre/fred.csv", "registre/absent.csv"]},
    ])
    return sc.evaluer(maintenant)


def test_etats(tmp_path, monkeypatch):
    r = _monter(tmp_path, monkeypatch, {"registre/vieux.csv": 10})
    e = {c["nom"]: c["etat"] for c in r["collectes"]}
    assert e == {"fred": "ok", "vieille": "retard", "muette": "absent", "creuse": "vide", "evenements": "ok",
                 "mixte": "partiel"}


def test_collecte_du_bot_en_retard_signalee_en_tete(tmp_path, monkeypatch):
    r = _monter(tmp_path, monkeypatch, {"registre/fred.csv": 9})
    assert {c["nom"] for c in r["collectes"][:2]} == {"fred", "mixte"} and sorted(r["alertes_bot"]) == ["fred", "mixte"]


def test_rythme_cron():
    assert sc._rythme_cron("41 */3 * * *") == 3 / 24
    assert sc._rythme_cron("17 5 * * *") == 1.0
    assert sc._rythme_cron("17 13 * * 1") == 7.0
    assert sc._rythme_cron("0 6 1 * *") == 30.0


def test_fichier_tout_juste_ajoute_attend_son_premier_passage(tmp_path, monkeypatch):
    """2026-12-04 : un fichier ajouté à la tâche depuis moins d'un rythme (+ 1 j) n'est pas « absent »."""
    from datetime import datetime, timedelta, timezone
    import sante_collectes as sc
    monkeypatch.chdir(tmp_path)
    t = datetime(2026, 12, 4, 20, tzinfo=timezone.utc)
    monkeypatch.setattr(sc, "collectes", lambda: [{"nom": "x", "lieu": "serveur", "rythme_jours": 1.0,
                                                   "definition": "serveur/taches/x.sh", "fichiers": ["registre/x.csv"]}])
    monkeypatch.setattr(sc, "serveur", lambda m: {})
    monkeypatch.setattr(sc, "ajoute_le", lambda d, c: t - timedelta(hours=10))
    assert sc.evaluer(t)["collectes"][0]["etat"] == "attente"
    monkeypatch.setattr(sc, "ajoute_le", lambda d, c: t - timedelta(days=3))
    assert sc.evaluer(t)["collectes"][0]["etat"] == "absent"
