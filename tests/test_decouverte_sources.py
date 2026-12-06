from datetime import date

import decouverte_sources as ds


def test_domaine_et_interdits():
    assert ds.domaine("https://www.reuters.com/world/") == "reuters.com"
    assert ds.domaine("nrc.gov") == "nrc.gov"
    assert ds.INTERDITS.search("polymarket.com") and not ds.INTERDITS.search("reuters.com")


def test_evaluer_par_associations(tmp_path):
    import recherche_index as ri
    import recherche_question as rq
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://i/{k}", "titre": f"Israel news {k}", "date": "2026-12-04", "genre": "flux"} for k in range(20)]
               + [{"lien": "https://e/1", "titre": "Eisenkot coalition", "date": "2026-12-04", "genre": "flux"}])
    q1 = "Will Gadi Eisenkot be serving as Prime Minister of Israel on December 31, 2026?"
    q2 = "Will Donald Trump and Vladimir Putin meet before 2027?"
    profils = [(q, rq.profil(c, rq.decouper(q, tmp_path / "x.jsonl"))) for q in (q1, q2)]
    arts = [{"titre": "Eisenkot unveils plan", "lien": "https://x/1", "jour": "2026-12-04"},       # nom fort : couvre q1
            {"titre": "Israel weather update", "lien": "https://x/2", "jour": "2026-12-03"},       # pays seul : non
            {"titre": "Trump praises economy", "lien": "https://x/3", "jour": "2026-12-03"},       # un nom sur deux : non
            {"titre": "Putin and Trump to talk by phone", "lien": "https://x/4", "jour": "2026-12-03"},   # couvre q2
            {"titre": "Eisenkot old", "lien": "https://x/5", "jour": "2026-09-01"}]                # trop vieux
    ev = ds.evaluer(arts, profils, date(2026, 12, 5))
    assert ev["recents"] == 4 and ev["parlants"] == 2 and len(ev["questions_couvertes"]) == 2
    assert [e["lien"] for e in ev["exemples"]] == ["https://x/1", "https://x/4"]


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
