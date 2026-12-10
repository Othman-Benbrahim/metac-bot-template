from datetime import date

import collecte_hackernews as ch

T = 1765357200      # 2025-12-10 09:00 UTC


def h(i, url, score, titre="Titre"):
    return {"id": i, "type": "story", "url": url, "score": score, "descendants": 10, "time": T, "title": titre}


def test_puits_une_fois_et_candidats(tmp_path, monkeypatch):
    monkeypatch.setattr(ch, "PRIVE", tmp_path)
    c = ch.ouvrir_base()
    n1 = ch.noter(c, [h(1, "https://www.exemple.org/a", 60), h(2, "https://exemple.org/b", 30),
                      h(3, "https://polymarket.com/x", 500), {"id": 4, "type": "story", "title": "Ask HN", "score": 900},
                      h(5, "https://exemple.org/c", 150), h(6, "https://exemple.org/d", 120)])
    assert [x["url"] for x in n1] == ["https://www.exemple.org/a", "https://exemple.org/c", "https://exemple.org/d"]
    n2 = ch.noter(c, [h(2, "https://exemple.org/b", 110), h(1, "https://www.exemple.org/a", 70)])
    assert [x["url"] for x in n2] == ["https://exemple.org/b"]                       # passe le seuil plus tard
    assert ch.candidats(c, date(2025, 12, 10), set()) == [("exemple.org", 3)]
    assert ch.candidats(c, date(2025, 12, 10), {"exemple.org"}) == []
    assert c.execute("SELECT score FROM histoire WHERE id = 1").fetchone()[0] == 70
