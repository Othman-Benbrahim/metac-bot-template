from datetime import date

import collecte_eurostat_calendrier as ce
import moments as mo

ICS = ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20270107\r\nSUMMARY:Flash estimate euro area infl\r\n"
       " ation - December 2026\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nDTSTART:20270108T100000\r\nSUMMARY:Euro area unemployment\\, "
       "November 2026\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nDTSTART:20270109\r\nSUMMARY:Tourism statistics\r\nEND:VEVENT\r\n"
       "BEGIN:VEVENT\r\nDTSTART:20251201\r\nSUMMARY:GDP old\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


def test_lecture_ics():
    L = ce.cles(ce.evenements(ICS), "2026-12-01")
    assert [(x["date"], x["indicateur"]) for x in L] == [("2027-01-07", "inflation"), ("2027-01-08", "chomage")]
    assert L[0]["titre"] == "Flash estimate euro area inflation - December 2026"
    assert L[1]["titre"] == "Euro area unemployment, November 2026"


class Rep:
    def __init__(self, code, texte=""):
        self.status_code, self.text = code, texte
    def raise_for_status(self):
        pass


class Client:
    def __init__(self, robots):
        self.robots, self.appels = robots, []
    def get(self, url):
        self.appels.append(url)
        return self.robots if url == ce.ROBOTS else Rep(200, ICS)


def test_robots_respecte(tmp_path, monkeypatch):
    monkeypatch.setattr(ce, "SORTIE", tmp_path / "c.csv")
    c = Client(Rep(200, "User-agent: *\nDisallow: /eurostat/cache/\n"))
    ce.principal(c)
    assert c.appels == [ce.ROBOTS] and not (tmp_path / "c.csv").exists()
    c = Client(Rep(200, "User-agent: *\nDisallow: /private/\n"))
    ce.principal(c)
    assert ce.ICS in c.appels and (tmp_path / "c.csv").read_text().startswith("date|indicateur|titre\n")


def test_bls_au_registre():
    M = mo.construire(date(2027, 1, 1), date(2027, 1, 31))
    bls = [m for m in M if "BLS" in m["evenement"]]
    assert {m["date"] for m in bls} == {"2027-01-08", "2027-01-13"}
    assert all(m["famille"] == "Statistique publiée" and m["pays"] == "US" for m in bls)
