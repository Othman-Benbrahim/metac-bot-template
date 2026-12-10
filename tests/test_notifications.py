import importlib
import json
import sys
from datetime import datetime, timezone

sys.path.insert(0, "serveur")
no = importlib.import_module("notifications")
T = """# commentaire
2026-12-14 10:00 | Essai de restauration | https://exemple.org
chaque lun,jeu 18:30 | Relevé de la carte
mauvaise ligne
"""


def test_lire_rappels():
    lundi = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    R = no.lire_rappels(T, lundi)
    assert [r["titre"] for r in R] == ["Essai de restauration", "Relevé de la carte"]
    assert R[1]["quand"].strftime("%Y-%m-%d %H:%M") == "2026-12-07 18:30" and R[0]["lien"] == "https://exemple.org"
    mardi = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
    assert [r["titre"] for r in no.lire_rappels(T, mardi)] == ["Essai de restauration"]


def test_a_envoyer_une_seule_fois():
    m = datetime(2026, 12, 14, 9, 5, tzinfo=timezone.utc)          # 10 h 05 à Paris
    R = no.lire_rappels(T, m)
    n = no.a_envoyer(m, R, [], {})
    assert [x["message"] for x in n] == ["Essai de restauration"]
    deja = {n[0]["cle"]: m.isoformat()}
    assert no.a_envoyer(m, R, [], deja) == []
    tard = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
    assert no.a_envoyer(tard, no.lire_rappels(T, tard), [], {}) == []   # plus de 3 jours : pas de rafale


def test_alertes(tmp_path):
    (tmp_path / "registre").mkdir()
    m = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    (tmp_path / "registre" / "sauvegarde-hf.json").write_text(json.dumps({"date": "2026-12-05T04:23Z", "etat": "ok", "octets": 5e8}))
    (tmp_path / "registre" / "serveur-disque.json").write_text(json.dumps({"alerte": False, "part_utilisee": 0.1}))
    A = no.alertes(m, tmp_path, {"reussi": False, "echecs": 2, "date": "2026-12-09T06:00:00Z"})
    assert [a["cle"] for a in A] == ["alerte:sauvegarde", "alerte:restauration:2026-12-09"]
    (tmp_path / "registre" / "sauvegarde-hf.json").write_text(json.dumps({"date": "2026-12-07T04:23Z", "etat": "ok", "octets": 5e8}))
    assert no.alertes(m, tmp_path, {"reussi": True}) == []
    deja = {"alerte:sauvegarde": "2026-12-07T08:00:00+00:00"}
    assert no.a_envoyer(m, [], [{"cle": "alerte:sauvegarde", "titre": "x"}], deja) == []      # déjà envoyée il y a 4 h


def test_publier_json(monkeypatch):
    vus = {}

    class Rep:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b""
    monkeypatch.setattr(no.urllib.request, "urlopen", lambda req, timeout: vus.update(corps=json.loads(req.data)) or Rep())
    no.publier("sujet-secret", {"cle": "rappel:x", "titre": "Rappel", "message": "Relevé é", "lien": "https://a"})
    assert vus["corps"] == {"topic": "sujet-secret", "title": "Rappel", "message": "Relevé é", "priority": 3,
                            "tags": ["bell"], "click": "https://a"}


def test_alerte_telephone_muet(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    m = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(no, "dernier_depot_telephone", lambda d: datetime(2026, 12, 9, 8, 16, tzinfo=timezone.utc))
    a = [x for x in no.alertes(m, tmp_path) if x["cle"] == "alerte:telephone"]
    assert a and "51 h" in a[0]["message"] and a[0]["lien"].endswith("tel.html")
    monkeypatch.setattr(no, "dernier_depot_telephone", lambda d: datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc))
    assert not [x for x in no.alertes(m, tmp_path) if x["cle"] == "alerte:telephone"]
    monkeypatch.setattr(no, "dernier_depot_telephone", lambda d: None)
    assert not [x for x in no.alertes(m, tmp_path) if x["cle"] == "alerte:telephone"]
