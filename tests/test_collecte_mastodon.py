from datetime import date

import collecte_mastodon as cm

J9, J10 = 1765238400, 1765324800          # 2025-12-09 et 2025-12-10 à 0 h UTC


def lien(url, comptes9, comptes10, titre="Titre"):
    return {"url": url, "title": titre, "published_at": "2025-12-09T08:00:00Z",
            "history": [{"day": str(J10), "accounts": str(comptes10), "uses": "1"},
                        {"day": str(J9), "accounts": str(comptes9), "uses": "1"}]}


def test_maximum_entre_instances_et_puits_une_fois(tmp_path, monkeypatch):
    monkeypatch.setattr(cm, "PRIVE", tmp_path)
    c = cm.ouvrir_base()
    n1 = cm.noter_liens(c, "a.social", [lien("https://www.exemple-info.org/x", 8, 5), lien("https://polymarket.com/e", 9, 9)])
    n2 = cm.noter_liens(c, "b.social", [lien("https://www.exemple-info.org/x", 12, 3)])
    assert [x["url"] for x in n1] == ["https://www.exemple-info.org/x"] and n2 == []      # marché exclu ; vu une fois
    lignes = dict(((j, k) for j, k in c.execute("SELECT jour, comptes FROM lien WHERE domaine = 'exemple-info.org'")))
    assert lignes == {"2025-12-09": 12, "2025-12-10": 5}
    inst = c.execute("SELECT instances FROM lien WHERE jour = '2025-12-09' AND domaine = 'exemple-info.org'").fetchone()[0]
    assert inst == "a.social b.social"
    assert cm.candidats(c, date(2025, 12, 10), set()) == []                              # 17 < 20
    monkeypatch.setattr(cm, "SEUIL_COMPTES", 15)
    assert cm.candidats(c, date(2025, 12, 10), set()) == [("exemple-info.org", 17)]
    assert cm.candidats(c, date(2025, 12, 10), {"exemple-info.org"}) == []


def test_tags_et_publication(tmp_path, monkeypatch):
    import csv
    import gzip
    monkeypatch.setattr(cm, "PRIVE", tmp_path)
    monkeypatch.setattr(cm, "DOSSIER", tmp_path / "pub")
    c = cm.ouvrir_base()
    cm.noter_tags(c, "a.social", [{"name": "Ukraine", "history": [{"day": str(J10), "accounts": "40", "uses": "90"}]}])
    cm.noter_tags(c, "b.social", [{"name": "ukraine", "history": [{"day": str(J10), "accounts": "30", "uses": "50"}]}])
    cm.publier(c, date(2025, 12, 10))
    L = list(csv.DictReader(gzip.open(tmp_path / "pub" / "mots-dieses-2025-12.csv.gz", "rt")))
    assert L == [{"jour": "2025-12-10", "tag": "ukraine", "comptes": "40", "messages": "90", "instances": "2"}]


def test_vers_puits(monkeypatch):
    import puits
    vus = []
    monkeypatch.setattr(puits, "ajouter", lambda lignes: vus.extend(lignes) or len(lignes))
    n = cm.vers_puits([{"url": "https://x.org/a", "title": "Port strike in  Rotterdam", "published_at": "2025-12-09T08:00Z"},
                       {"url": "https://x.org/b", "title": "Vieux", "published_at": "2020-01-01"}], date(2025, 12, 10))
    assert n == 2 and vus[0]["jour"] == "2025-12-09" and vus[0]["titre"] == "Port strike in Rotterdam"
    assert vus[1]["jour"] == "2025-12-10" and vus[0]["famille"] == "mastodon"


def test_instances_lues():
    L = cm.lire_instances()
    assert "mastodon.social" in L and all(not x.startswith("#") for x in L) and len(L) >= 30
