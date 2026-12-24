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


def test_arxiv_exception_lots_et_arret():
    """2026-12-19 : exception arXiv : 10 s entre deux requêtes, arrêt au premier échec en gardant les lots lus."""
    import urllib.error

    import veille_articles as v
    atom = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2612.00001v1</id>'
            b'<title>T</title><summary>S</summary><published>2026-12-18T00:00:00Z</published></entry></feed>')
    pauses, appels = [], []

    def lire(u):
        appels.append(u)
        if len(appels) == 2:
            raise urllib.error.HTTPError(u, 429, "Too Many", {}, None)
        return atom
    mots = {"fort": [f"terme{i}" for i in range(40)], "faible": []}
    lus, err = v.arxiv(mots, 2, attendre=pauses.append, lire=lire)
    assert len(appels) == 2 and pauses == [10]          # 40 expressions → 3 lots prévus, arrêt au 2e
    assert [a["id"] for a in lus] == ["arxiv:2612.00001"] and "lot 2" in err


def test_get_arxiv_429_retry_after(monkeypatch):
    import urllib.error
    import urllib.request

    import veille_articles as v
    n = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"ok"

    def ouvrir(req, timeout=60):
        n.append(1)
        if len(n) == 1:
            raise urllib.error.HTTPError("u", 429, "x", {"Retry-After": "120"}, None)
        return R()
    monkeypatch.setattr(urllib.request, "urlopen", ouvrir)
    attentes = []
    assert v._get_arxiv("https://export.arxiv.org/api/query", attendre=attentes.append) == b"ok" and attentes == [120]


def test_arxiv_exception_politesse():
    import politesse
    assert politesse.autorise(None, "https://export.arxiv.org/api/query?search_query=x")
    # l'exception ne couvre que /api/ : les flux de export.arxiv.org restent soumis au robots.txt
    assert not any(k.endswith("/") and "https://export.arxiv.org/rss/cs.AI".startswith(k) for k in politesse.API_OFFICIELLES)
    assert "https://export.arxiv.org" not in politesse.API_OFFICIELLES


def test_arxiv_lot_en_panne_ne_bloque_pas():
    """2026-12-20 : un délai dépassé saute le lot ; deux de suite arrêtent arXiv ; un 429 arrête aussitôt."""
    import veille_articles as v
    atom = (b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2612.00002v1</id>'
            b'<title>T</title><summary>S</summary><published>2026-12-18T00:00:00Z</published></entry></feed>')
    mots = {"fort": [f"terme{i}" for i in range(48)], "faible": []}      # 3 lots
    appels = []

    def lire(u):
        appels.append(u)
        if len(appels) == 1:
            raise TimeoutError("lent")
        return atom
    lus, err = v.arxiv(mots, 2, attendre=lambda s: None, lire=lire)
    assert len(appels) == 3 and len(lus) == 1 and "lot 1 : TimeoutError" in err

    appels.clear()
    lus, err = v.arxiv(mots, 2, attendre=lambda s: None, lire=lambda u: (_ for _ in ()).throw(TimeoutError()))
    assert "lot 2" in err and lus == []


def test_attente_arxiv_cumule_puis_se_vide(tmp_path):
    import veille_articles as va
    f = tmp_path / "attente.json"
    assert va.prendre_attente(f) == ([], ["arXiv (aucun relevé différé)"])
    va.mettre_en_attente([{"id": "a1", "titre": "x"}], None, f)
    d = va.mettre_en_attente([{"id": "a1", "titre": "x"}, {"id": "a2", "titre": "y"}], "429 (lot 2 ; 1 articles gardés)", f)
    assert [a["id"] for a in d["articles"]] == ["a1", "a2"] and len(d["releves"]) == 2
    arts, errs = va.prendre_attente(f)
    assert [a["id"] for a in arts] == ["a1", "a2"]
    assert len(errs) == 1 and "429" in errs[0] and errs[0].startswith("arXiv (relevé du ")
    assert [a["id"] for a in va.prendre_attente(f)[0]] == ["a1", "a2"]      # rien n'est vidé avant le ticket
    va.vider_attente(2, f)
    assert va.prendre_attente(f) == ([], ["arXiv (aucun relevé différé)"])


def test_attente_arxiv_fichier_illisible(tmp_path):
    import veille_articles as va
    f = tmp_path / "attente.json"
    f.write_text("pas du json", encoding="utf-8")
    assert va.lire_attente(f) == {}
    d = va.mettre_en_attente([{"id": "b"}], None, f)
    assert [a["id"] for a in d["articles"]] == ["b"]
