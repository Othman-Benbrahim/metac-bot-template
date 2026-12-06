from datetime import date

import decouverte_sources as ds


def test_domaine_et_interdits():
    assert ds.domaine("https://www.reuters.com/world/") == "reuters.com"
    assert ds.domaine("nrc.gov") == "nrc.gov"
    assert ds.INTERDITS.search("polymarket.com") and not ds.INTERDITS.search("reuters.com")


def test_evaluer():
    arts = [{"titre": "Lavrov arrives in Florida", "lien": "https://x/1", "jour": "2026-12-04"},
            {"titre": "Weather update", "lien": "https://x/2", "jour": "2026-12-03"},
            {"titre": "Lavrov old", "lien": "https://x/3", "jour": "2026-09-01"}]
    ev = ds.evaluer(arts, [{"lavrov"}], date(2026, 12, 5))
    assert ev["recents"] == 2 and ev["parlants"] == 1 and ev["exemples"][0]["lien"] == "https://x/1"


def test_decision_ajouter_refuser(tmp_path, monkeypatch):
    import importlib, json, sys, io
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    props = tmp_path / "p.json"
    aj = tmp_path / "a.json"
    props.write_text(json.dumps([{"id": "nrc.gov", "domaine": "nrc.gov", "flux": "https://nrc.gov/rss", "statut": "proposee"},
                                 {"id": "x.org", "domaine": "x.org", "flux": "https://x.org/feed", "statut": "proposee"}]))
    monkeypatch.setattr(api, "SOURCES_PROPOSEES", props)
    monkeypatch.setattr(api, "SOURCES_AJOUTEES", aj)

    class Faux:
        def __init__(self, corps):
            self.headers = {"Content-Length": str(len(corps))}
            self.rfile = io.BytesIO(corps)
            self.reponse = None

        def _json(self, code, d):
            self.reponse = (code, d)
    for ident, dec in (("nrc.gov", "ajouter"), ("x.org", "refuser")):
        f = Faux(json.dumps({"id": ident, "decision": dec}).encode())
        api.Gestion._source(f)
        assert f.reponse[0] == 200
    assert [a["domaine"] for a in json.loads(aj.read_text())] == ["nrc.gov"]
    assert api.sources_en_attente() == []
    assert {x["statut"] for x in json.loads(props.read_text())} == {"ajoutee", "refusee"}


def test_trouver_flux_respecte_robots():
    import types
    import politesse
    politesse._ROBOTS.clear()
    rss = (b'<?xml version="1.0"?><rss><channel><item><title>NRC approves Palisades restart</title>'
           b'<link>https://ex.gov/a</link><pubDate>Thu, 04 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>')

    class Client:
        def get(self, url, **k):
            pages = {"https://ex.gov/robots.txt": (200, b"User-agent: *\nDisallow: /private\n"),
                     "https://ex.gov": (200, b'<html><link rel="alternate" type="application/rss+xml" href="/news.xml"></html>'),
                     "https://ex.gov/news.xml": (200, rss),
                     "https://non.gov/robots.txt": (200, b"User-agent: *\nDisallow: /\n")}
            code, corps = pages.get(url, (404, b""))
            return types.SimpleNamespace(status_code=code, content=corps, text=corps.decode(), url=url)
    url, arts = ds.trouver_flux(Client(), "https://ex.gov")
    assert url == "https://ex.gov/news.xml" and arts[0]["titre"] == "NRC approves Palisades restart"
    assert ds.trouver_flux(Client(), "https://non.gov") is None              # robots.txt : tout refusé
