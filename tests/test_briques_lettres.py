"""2026-12-06 : section « Briques » (catégories, propositions de l'auteur) et lettres d'information."""
import importlib
import json
import sys
import threading
import types
import urllib.request
from datetime import date
from http.server import ThreadingHTTPServer

import briques_categories as bc
import decouverte_sources as ds
import lettres
import recherche_index as ri

COURRIEL = b"""From: Lettre IAEA <news@iaea.org>
To: ab12cd34@lettres.visiondufutur.com
Subject: =?utf-8?q?IAEA_weekly_=E2=80=94_safeguards?=
Date: Sat, 05 Dec 2026 09:00:00 +0000
MIME-Version: 1.0
Content-Type: text/html; charset=utf-8

<html><body><p>Texte du corps a ne jamais garder.</p>
<a href="https://www.iaea.org/newscenter/news/iaea-inspectors-return-to-zaporizhzhia">IAEA inspectors return to Zaporizhzhia nuclear plant</a>
<a href="https://www.iaea.org/x">ici</a>
<img src="https://track.example/pixel.png">
<a href="https://iaea.us1.list-manage.com/unsubscribe?u=1">Unsubscribe</a>
</body></html>
"""


def _vers(tmp_path, monkeypatch):
    for nom, f in (("ADRESSES", "lettres.json"), ("COURRIELS", "lettres-courriels.jsonl"), ("SECRET", "secret.txt")):
        monkeypatch.setattr(lettres, nom, tmp_path / f)
    monkeypatch.setattr(lettres, "DOSSIER", tmp_path)


def test_lettres_cycle(tmp_path, monkeypatch):
    _vers(tmp_path, monkeypatch)
    x = lettres.creer("IAEA", "theme:non-proliferation:aiea")
    assert x["adresse"].endswith("@" + lettres.DOMAINE) and len(x["local"]) == 8
    assert lettres.recevoir("inconnu@" + lettres.DOMAINE, COURRIEL)[0] == 404
    assert lettres.recevoir(x["adresse"], COURRIEL) == (200, "reçu")
    ligne = (tmp_path / "lettres-courriels.jsonl").read_text()
    assert "jamais garder" not in ligne                                       # corps jeté
    m = lettres.lister()[0]
    assert m["recus"] == 1 and m["dernier"]["sujet"] == "IAEA weekly — safeguards"
    assert m["dernier"]["expediteur"] == "iaea.org"
    liens = m["dernier"]["liens"]
    assert not any("pixel" in l["url"] for l in liens)                        # images jamais gardées
    assert [l["bruit"] for l in liens] == [False, False, True]                # désabonnement repéré
    docs = lettres.documents()
    titres = {d["titre"] for d in docs}
    assert "IAEA inspectors return to Zaporizhzhia nuclear plant" in titres and "ici" not in titres
    assert all(d["source"] == "Lettre : IAEA" for d in docs)
    assert lettres.supprimer(x["local"]) and lettres.lister() == []
    assert lettres.recevoir(x["adresse"], COURRIEL)[0] == 404                  # adresse supprimée : refus


def test_secret(tmp_path, monkeypatch):
    _vers(tmp_path, monkeypatch)
    assert not lettres.secret_ok("x")                                           # pas encore de secret
    s = lettres.secret()
    assert len(s) > 30 and lettres.secret() == s and lettres.secret_ok(s) and not lettres.secret_ok(s + "x")


def test_categories(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://a/{k}", "titre": f"Ramaphosa meets ministers {k}", "date": "2026-12-01",
                    "source": "A", "genre": "flux"} for k in range(5)]
               + [{"lien": "https://a/x", "titre": "ASEAN summit opens", "date": "2026-12-02", "source": "A", "genre": "flux"}])
    eco = tmp_path / "eco"
    eco.mkdir()
    (eco / "asie.yaml").write_text("theme: asie\nnom: Asie du Sud-Est\ncompartiments:\n"
                                   "  - id: asean\n    nom: ASEAN\n    elements: ['mécanisme : le consensus freine les sanctions']\n"
                                   "  - id: mer\n    nom: Mer de Chine méridionale\n", encoding="utf-8")
    donnees = {"termes": [{"terme": "South China Sea", "rattachement": ["asie:mer"]}],
               "noeuds": [{"id": "asie:mer", "sorte": "compartiment", "couverture": {"statut": "a_trouver"}}]}
    ents = {"entites": [{"id": 1, "nom": "Matamela Cyril Ramaphosa", "sorte": "dirigeant public", "chef": True, "comps": []},
                        {"id": 2, "nom": "Balendra Shah", "sorte": "dirigeant public", "chef": True, "comps": ["asie:asean"]},
                        {"id": 3, "nom": "Klaas Knot", "sorte": "banque centrale", "org": "De Nederlandsche Bank", "comps": []}],
            "cocites": []}
    r = bc.calculer(c, eco, donnees, ents, {"famille:election": [{"source": "x"}]}, date(2026, 12, 6))
    th = {t["nom"]: t for t in r["themes"]}
    assert th["Mer de Chine méridionale"]["mots"] == ["South China Sea"] and r["themes"][0]["statut_carte"] == "a_trouver"
    assert th["ASEAN"]["mecanismes"] == ["le consensus freine les sanctions"] and th["ASEAN"]["articles_60j"] == 1
    noms = [e["nom"] for e in r["entites"]]
    assert "Matamela Cyril Ramaphosa" not in noms                              # « Ramaphosa » cité 5 fois : couvert
    assert noms[:1] == ["Balendra Shah"] and "Klaas Knot" in noms
    assert next(e for e in r["entites"] if e["nom"] == "Balendra Shah")["themes"] == ["ASEAN"]
    assert next(f for f in r["familles"] if f["id"] == "famille:election")["sources_brique"] == 1


def test_traiter_propositions(tmp_path, monkeypatch):
    import politesse
    politesse._ROBOTS.clear()
    monkeypatch.setattr(ds, "PROPOSITIONS", tmp_path / "p.json")
    monkeypatch.setattr(ds, "AJOUTEES", tmp_path / "a.json")
    monkeypatch.setattr(ds, "VALIDEES", tmp_path / "absent.json")
    cat = tmp_path / "cat.yaml"
    cat.write_text("flux: https://deja.org/rss\n")
    rss = (b'<?xml version="1.0"?><rss><channel><item><title>Central bank holds rates</title>'
           b'<link>https://bon.org/a</link><pubDate>Thu, 03 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>')

    class Client:
        def get(self, url, **k):
            pages = {"https://bon.org/feed.xml": (200, rss), "https://ferme.org/robots.txt": (200, b"User-agent: *\nDisallow: /\n")}
            code, corps = pages.get(url, (404, b""))
            return types.SimpleNamespace(status_code=code, content=corps, text=corps.decode(), url=url)
    props = [{"id": str(i), "url": u, "categorie": "famille:banque_centrale", "mots": ["central bank"], "statut": "en_attente"}
             for i, u in enumerate(["https://bon.org/feed.xml", "polymarket.com", "https://deja.org", "https://ferme.org",
                                    "https://vide.org"])]
    (tmp_path / "p.json").write_text(json.dumps(props))
    r = ds.traiter_propositions(Client(), date(2026, 12, 6), cat)
    st = {x["url"]: (x["statut"], x["raison"]) for x in json.loads((tmp_path / "p.json").read_text())}
    assert st["https://bon.org/feed.xml"][0] == "ajoutee"                      # adresse du flux collée telle quelle
    assert st["polymarket.com"][0] == "refusee" and st["https://deja.org"] == ("ajoutee", "déjà suivie par la carte")
    assert st["https://ferme.org"][0] == "refusee" and "robots" in st["https://ferme.org"][1]
    assert st["https://vide.org"][0] == "sans_flux"
    aj = json.loads((tmp_path / "a.json").read_text())
    assert aj == [{**aj[0], "domaine": "bon.org", "categorie": "famille:banque_centrale", "mots": ["central bank"],
                   "origine": "auteur"}]
    assert r["propositions_traitees"] == 5
    import recherche_briques as rbq
    c = ri.ouvrir(tmp_path / "i.sqlite")
    t = rbq.calculer(c, {}, aj)["termes"]
    assert t["famille:banque_centrale"][0]["source"] == "bon.org" and t["central"][0]["source"] == "bon.org"


def test_api_briques_et_lettres(tmp_path, monkeypatch):
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    _vers(tmp_path, monkeypatch)
    monkeypatch.setattr(api, "PROPOSITIONS", tmp_path / "props.json")
    monkeypatch.setattr(ri, "INDEX", tmp_path / "index.sqlite")
    (tmp_path / "briques-categories.json").write_text(json.dumps({"date": "2026-12-06", "entites": [{"id": "entite:2"}]}))
    monkeypatch.setenv("RECHERCHE_CLE", "k")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), api.Gestion)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def appel(chemin, corps=None, entetes=None, brut=None):
        donnees = brut if brut is not None else (json.dumps(corps).encode() if corps is not None else None)
        req = urllib.request.Request(base + chemin, data=donnees, headers={"X-Cle": "k", "Content-Type": "application/json",
                                                                           **(entetes or {})})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    try:
        assert appel("/api/briques")[1]["entites"] == [{"id": "entite:2"}]
        code, r = appel("/api/proposition", {"url": "https://bon.org", "categorie": "entite:2", "mots": ["Balendra Shah"]})
        assert code == 200 and r["proposition"]["statut"] == "en_attente"
        assert appel("/api/proposition", {"url": "pas une adresse"})[0] == 400
        assert appel("/api/briques")[1]["propositions"][0]["url"] == "https://bon.org"
        code, r = appel("/api/lettre", {"action": "creer", "nom": "IAEA"})
        adresse = r["adresse"]["adresse"]
        assert appel("/api/courriel", brut=COURRIEL, entetes={"X-Destinataire": adresse})[0] == 401   # sans secret
        secret = appel("/api/lettres/secret")[1]["secret"]
        code, r = appel("/api/courriel", brut=COURRIEL, entetes={"X-Destinataire": adresse, "X-Lettre-Secret": secret,
                                                                  "X-Cle": ""})
        assert code == 200
        l = appel("/api/lettres")[1]
        assert l["secret_pret"] and l["adresses"][0]["recus"] == 1
        assert appel("/api/lettre", {"action": "supprimer", "local": l["adresses"][0]["local"]})[0] == 200
        assert appel("/api/lettres")[1]["adresses"] == []
    finally:
        srv.shutdown()


def test_propositions_validees_reprises_une_fois(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "PROPOSITIONS", tmp_path / "p.json")
    monkeypatch.setattr(ds, "AJOUTEES", tmp_path / "a.json")
    monkeypatch.setattr(ds, "VALIDEES", tmp_path / "v.json")
    (tmp_path / "v.json").write_text(json.dumps([{"id": "g1", "url": "https://vide.org", "mots": ["x"]}]))

    class Client:
        def get(self, url, **k):
            return types.SimpleNamespace(status_code=404, content=b"", text="", url=url)
    ds.traiter_propositions(Client(), date(2026, 12, 7), tmp_path / "cat.yaml")
    ds.traiter_propositions(Client(), date(2026, 12, 8), tmp_path / "cat.yaml")
    p = json.loads((tmp_path / "p.json").read_text())
    assert len(p) == 1 and p[0]["id"] == "g1" and p[0]["statut"] == "sans_flux"
