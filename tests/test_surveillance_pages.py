import json
from datetime import date, datetime, timezone

import surveillance_pages as sp

FAM = {"Banque centrale": ["https://www.federalreserve.gov/newsevents/pressreleases.htm",
                           "https://www.boj.or.jp/en/mopo/mpmdeci/index.htm"],
       "Sommet, rencontre": ["https://www.consilium.europa.eu/en/meetings/"],
       "Élection": ["https://www.wikidata.org"]}
M = [{"date": "2026-12-09", "evenement": "réunion du FOMC", "famille": "Banque centrale",
      "page": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"},
     {"date": "2026-12-14", "evenement": "Foreign Affairs Council", "famille": "Sommet, rencontre",
      "page": "https://www.consilium.europa.eu/en/meetings/fac/2026/12/14/"},
     {"date": "2026-12-11", "evenement": "élection", "famille": "Élection", "page": "https://www.wikidata.org/wiki/Q1"},
     {"date": "2026-12-30", "evenement": "trop loin", "famille": "Banque centrale", "page": "https://a.org/"},
     {"date": "2026-11-20", "evenement": "passé", "famille": "Banque centrale", "page": "https://b.org/"},
     {"date": "2026-12-14", "evenement": "G20", "famille": "Sommet, rencontre", "page": "G20 Research Group (texte)"}]


def test_liens_familles(tmp_path):
    f = tmp_path / "s.csv"
    f.write_text("# c\nfamille|sources|liens\nA|x|https://a.org ; https://b.org\nB|y|\n", encoding="utf-8")
    assert sp.liens_familles(f) == {"A": ["https://a.org", "https://b.org"], "B": []}


def test_voulues():
    P = sp.voulues(M, FAM, date(2026, 12, 7))
    urls = [p["url"] for p in P]
    # page du moment + page de décision du même site ; pas la Banque du Japon, pas la liste générale du Conseil,
    # pas Wikidata, pas un texte qui n'est pas une adresse, rien hors de la fenêtre
    assert urls == ["https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
                    "https://www.federalreserve.gov/newsevents/pressreleases.htm",
                    "https://www.consilium.europa.eu/en/meetings/fac/2026/12/14/"]
    assert sp.titre_page(P[0]) == "2026-12-09 · réunion du FOMC"


class FausseApi:
    def __init__(self, watches=None):
        self.w = dict(watches or {})
        self.h = {}
        self.n = 0

    def liste(self):
        return {u: {"url": w} for u, w in self.w.items()}

    def ajouter(self, url, titre, ua):
        self.n += 1
        u = f"u{self.n}"
        self.w[u] = url
        return u

    def retirer(self, u):
        del self.w[u]

    def historique(self, u):
        return self.h.get(u, [])


def test_synchroniser_robots_et_retraits():
    api = FausseApi({"ex": "https://news.ycombinator.com/"})
    P = sp.voulues(M, FAM, date(2026, 12, 7))
    etat = {"vus": {"ex": 1}}
    b = sp.synchroniser(api, P, lambda u: "consilium" not in u, "UA", etat)
    assert b == {"ajoutees": 2, "retirees": 1, "refus_robots": 1, "surveillees": 2}
    assert sorted(api.w.values()) == sorted(P[i]["url"] for i in (0, 1))
    assert "ex" not in etat["vus"] and set(etat["pages"]) == {"u1", "u2"}
    # second passage : rien de neuf
    b = sp.synchroniser(api, P, lambda u: True, "UA", etat)
    assert b["ajoutees"] == 1 and b["retirees"] == 0  # la page refusée avant est maintenant permise


def ts(j, h=12):
    return int(datetime(2026, 12, j, h, tzinfo=timezone.utc).timestamp())


def test_relever():
    api = FausseApi()
    etat = {"pages": {"u1": {"url": "https://www.federalreserve.gov/x", "moments": [{"date": "2026-12-09",
                                                                                    "evenement": "réunion du FOMC"}]}}}
    api.h["u1"] = [ts(1)]
    n, b = sp.relever(api, etat, datetime(2026, 12, 1, 13, tzinfo=timezone.utc))
    assert n == [] and b["changements"] == 0          # première vue : base, pas d'alerte
    api.h["u1"] = [ts(1), ts(3)]                       # changement hors de la fenêtre d'alerte : gardé, pas d'alerte
    n, b = sp.relever(api, etat, datetime(2026, 12, 3, 13, tzinfo=timezone.utc))
    assert n == [] and b["changements"] == 1
    api.h["u1"] = [ts(1), ts(3), ts(8)]                # dans la fenêtre : alerte
    n, b = sp.relever(api, etat, datetime(2026, 12, 8, 13, tzinfo=timezone.utc))
    assert len(n) == 1 and "réunion du FOMC" in n[0]["titre"] and n[0]["lien"] == "https://www.federalreserve.gov/x"
    api.h["u1"] = [ts(3), ts(8), ts(8, 18)]            # moins de 12 h après : pas de seconde alerte
    n, b = sp.relever(api, etat, datetime(2026, 12, 8, 19, tzinfo=timezone.utc))
    assert n == [] and b["changements"] == 1
    assert len(etat["changements"]) == 3
    # aucun texte de page dans l'état : titres, dates, sites
    for c in etat["changements"].values():
        assert set(c) == {"titre", "date", "source"} and c["source"] == "www.federalreserve.gov"


def test_relever_decision_lue():
    api = FausseApi()
    m = {"date": "2026-12-09", "evenement": "réunion du FOMC", "famille": "Banque centrale", "pays": "US"}
    etat = {"pages": {"u1": {"url": "https://www.federalreserve.gov/x", "moments": [m]}}}
    lue = {"v": None}
    api.h["u1"] = [ts(1)]
    sp.relever(api, etat, datetime(2026, 12, 1, 13, tzinfo=timezone.utc), lambda _: lue["v"])
    api.h["u1"] = [ts(1), ts(9, 10)]                   # communiqué pas encore publié : alerte ordinaire
    n, _ = sp.relever(api, etat, datetime(2026, 12, 9, 10, tzinfo=timezone.utc), lambda _: lue["v"])
    assert len(n) == 1 and "a changé" in n[0]["titre"]
    lue["v"] = "Fed : statu quo, borne haute de la fourchette à 4,00 %"
    api.h["u1"] = [ts(1), ts(9, 10), ts(9, 19)]        # moins de 12 h après, mais décision lue : notifiée
    n, _ = sp.relever(api, etat, datetime(2026, 12, 9, 20, tzinfo=timezone.utc), lambda _: lue["v"])
    assert len(n) == 1 and n[0]["titre"] == lue["v"]
    api.h["u1"] = [ts(1), ts(9, 10), ts(9, 19), ts(9, 22)]   # une seule fois par moment
    n, _ = sp.relever(api, etat, datetime(2026, 12, 9, 23, tzinfo=timezone.utc), lambda _: lue["v"])
    assert n == []


def test_documents(tmp_path):
    f = tmp_path / "e.json"
    f.write_text(json.dumps({"changements": {"https://a.org/#modifiee-1": {"titre": "T", "date": "2026-12-08",
                                                                          "source": "a.org"}}}))
    assert sp.documents(f) == [{"lien": "https://a.org/#modifiee-1", "titre": "T", "date": "2026-12-08", "source": "a.org",
                                "genre": "flux", "themes": "Page qui tranche"}]
    assert sp.documents(tmp_path / "absent.json") == []


def test_cle_api(tmp_path):
    (tmp_path / "changedetection.json").write_text(json.dumps({"settings": {"application": {"api_access_token": "k"}}}))
    assert sp.cle_api(tmp_path) == "k"
