import json
import types
from datetime import date

import lecteur_pages as lp

HTML = """<html><body><nav><a href="/politique/un-titre-de-menu-tres-long-et-inutile">Un titre de menu très long et inutile</a></nav>
<main>
<a href="/2026/12/05/accord-sur-le-budget-europeen">Accord trouvé sur le budget européen pour 2027</a>
<a href="https://www.exemple.org/analyses/la-banque-centrale-pourrait-baisser-ses-taux">La banque centrale pourrait baisser ses taux en mars</a>
<a href="/tag/economie">Tous les articles sur l'économie et la finance mondiale</a>
<a href="https://ailleurs.com/article-externe-tres-interessant">Un article externe très intéressant à lire</a>
<a href="/court">Trop court</a>
<a href="/2026/12/05/accord-sur-le-budget-europeen#commentaires">Accord trouvé sur le budget européen pour 2027</a>
</main><footer><a href="/mentions-legales-du-site-et-autres">Mentions légales du site et autres informations</a></footer></body></html>"""


def test_articles():
    A = lp.articles(HTML, "https://exemple.org/actualites")
    assert [a["lien"] for a in A] == ["https://exemple.org/2026/12/05/accord-sur-le-budget-europeen",
                                      "https://www.exemple.org/analyses/la-banque-centrale-pourrait-baisser-ses-taux"]
    assert A[0]["date_url"] == "2026-12-05" and A[1]["date_url"] == ""


def test_pages_a_lire(tmp_path):
    (tmp_path / "l.txt").write_text("# commentaire\nhttps://a.org/news | Économie\nhttps://b.org/\n")
    (tmp_path / "p.json").write_text(json.dumps([{"url": "c.org", "statut": "sans_flux", "categorie_nom": "Santé"},
                                                 {"url": "d.org", "statut": "ajoutee"}]))
    P = lp.pages_a_lire(tmp_path / "l.txt", tmp_path / "p.json")
    assert P == [{"url": "https://a.org/news", "categorie": "Économie"}, {"url": "https://b.org/", "categorie": ""},
                 {"url": "https://c.org", "categorie": "Santé"}]


def test_lire_robots_etat_et_documents(tmp_path, monkeypatch):
    import politesse
    politesse._ROBOTS.clear()

    class Client:
        def get(self, url, **k):
            pages = {"https://exemple.org/actualites": (200, HTML),
                     "https://ferme.org/robots.txt": (200, "User-agent: *\nDisallow: /\n")}
            code, t = pages.get(url, (404, ""))
            return types.SimpleNamespace(status_code=code, text=t, content=t.encode())
    etat = {"articles": {"https://exemple.org/vieux": {"titre": "x", "date": "2026-09-01", "vu_le": "2026-09-01", "source": "exemple.org"}}}
    b = lp.lire(Client(), [{"url": "https://exemple.org/actualites", "categorie": "Éco"}, {"url": "https://ferme.org/news"},
                           {"url": "https://mort.org/news"}], etat, date(2026, 12, 7), pause=0)
    assert b == {"pages": 3, "lues": 1, "refusees": 1, "echecs": 1, "nouveaux": 2}
    assert "https://exemple.org/vieux" not in etat["articles"]                       # plus de 60 jours
    a = etat["articles"]["https://www.exemple.org/analyses/la-banque-centrale-pourrait-baisser-ses-taux"]
    assert a["date"] == "2026-12-07" and a["categorie"] == "Éco"                     # pas de date dans l'adresse
    f = tmp_path / "e.json"
    f.write_text(json.dumps(etat))
    D = lp.documents(f)
    assert len(D) == 2 and all(d["genre"] == "flux" and d["source"] == "exemple.org" for d in D)
    b2 = lp.lire(Client(), [{"url": "https://exemple.org/actualites"}], etat, date(2026, 12, 8), pause=0)
    assert b2["nouveaux"] == 0 and etat["articles"][a and "https://exemple.org/2026/12/05/accord-sur-le-budget-europeen"]["vu_le"] == "2026-12-07"
