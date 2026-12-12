"""2026-12-08 : lien en clair dans la veille d'articles, et notification du serveur. Sans réseau."""
import veille_articles as va


def test_lien_en_clair():
    a = {"titre": "Un article", "url": "https://arxiv.org/abs/2612.09876", "source": "arXiv", "date": "2026-12-06",
         "score": 10, "forts": ["ACLED"], "faibles": [], "resume": "Résumé."}
    t = va.rediger([a], "", [], 2)
    assert "Lien : https://arxiv.org/abs/2612.09876" in t.splitlines()
    assert "Lien : (aucun)" in va.rediger([dict(a, url="")], "", [], 2)


def test_avis():
    assert va.avis(0, "2026-12-08", 0) is None
    n = va.avis(12, "2026-12-08", 1)
    assert n["titre"] == "Veille du 2026-12-08 : 12 articles (1 source indisponible)"
    assert n["lien"].endswith("/veille/semaine-2026-12-08.md") and n["cle"].startswith("rappel:")


def test_aviser_sans_sujet(monkeypatch):
    monkeypatch.delenv("NTFY_SUJET", raising=False)
    assert va.aviser(3, "2026-12-08", 0).startswith("pas de notification")


def test_ticket(monkeypatch):
    monkeypatch.delenv("VEILLE_JETON_GITHUB", raising=False)
    assert va.ouvrir_ticket("x", "2026-12-08", 0) == "Rien de retenu : pas de ticket."
    assert va.ouvrir_ticket("x", "2026-12-08", 3).startswith("pas de ticket")
    long = "a" * 70000
    c = va.corps_ticket(long, "2026-12-08")
    assert len(c) < 60000 and c.endswith("/veille/semaine-2026-12-08.md\n")
    assert va.corps_ticket("court", "2026-12-08") == "court"


def test_titres_exclus(tmp_path):
    f = tmp_path / "exclus.txt"
    f.write_text("# commentaire\nvoclab\n", encoding="utf-8")
    assert va.lire_exclus(f) == ["voclab"]
    mots = {"fort": ["SKOS"], "faible": []}
    arts = [{"id": "z:1", "titre": "VocLab: SKOS Controlled Vocabulary Management", "resume": "SKOS SKOS", "source": "Zenodo"},
            {"id": "z:2", "titre": "Autre outil SKOS", "resume": "SKOS", "source": "Zenodo"}]
    assert [a["id"] for a in va.trier(arts, mots, set(), 10, exclus=["voclab"])] == ["z:2"]
