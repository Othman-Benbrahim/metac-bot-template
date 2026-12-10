from datetime import date

import collecte_current_events as ce

HTML = """<div class="current-events-content description">
<div role="heading" aria-level="3"><b>Armed conflicts and attacks</b></div>
<ul><li><a href="/wiki/Sudan">Sudanese civil war</a>
<ul><li>The RSF shells a market in <a href="/wiki/El_Fasher">El Fasher</a>, killing 12 people.
<a rel="nofollow" class="external text" href="https://www.reuters.com/world/africa/x">(Reuters)</a>
<a class="external text" href="https://apnews.com/article/y">(AP)</a></li></ul></li></ul>
<div role="heading" aria-level="3"><b>Business and economy</b></div>
<ul><li>Short.<a class="external text" href="https://x.org/a">(X)</a></li>
<li>The Wikimedia Foundation publishes its annual report on donations and spending.
<a class="external text" href="https://foundation.wikimedia.org/r">(WMF)</a></li></ul></div>"""


def test_evenements():
    evs = ce.evenements(HTML)
    assert len(evs) == 1
    e = evs[0]
    assert e["texte"] == "The RSF shells a market in El Fasher, killing 12 people."
    assert e["liens"] == ["https://www.reuters.com/world/africa/x", "https://apnews.com/article/y"]
    assert e["rubrique"] == "Armed conflicts and attacks"


def test_noter_et_candidats(tmp_path, monkeypatch):
    monkeypatch.setattr(ce, "PRIVE", tmp_path)
    c = ce.ouvrir_base()
    evs = ce.evenements(HTML)
    n1 = ce.noter(c, date(2026, 12, 9), evs)
    assert [x["lien"] for x in n1] == ["https://www.reuters.com/world/africa/x", "https://apnews.com/article/y"]
    assert ce.noter(c, date(2026, 12, 9), evs) == []
    for i in range(3):
        ce.noter(c, date(2026, 12, 9), [{"texte": "x" * 30, "liens": [f"https://www.dailystar.example/{i}"], "rubrique": ""}])
    assert ce.candidats(c, date(2026, 12, 10), set()) == [("dailystar.example", 3)]
    assert ce.page(date(2026, 12, 9)) == "Portal:Current_events/2026_December_9"
