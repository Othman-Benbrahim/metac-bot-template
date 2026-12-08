from datetime import date

from mise_au_point import extraction_population as ep

FED = """<h4>2025</h4><table><tr><th>Date</th><th>Increase</th><th>Decrease</th><th>Level (%)</th></tr>
<tr><td>December 11</td><td>0</td><td>25</td><td>3.50-3.75</td></tr>
<tr><td>September 18</td><td>0</td><td>25</td><td>4.00-4.25</td></tr></table>
<h4>2024</h4><table><tr><td>December 19</td><td>0</td><td>25</td><td>4.25-4.50</td></tr></table>"""

BCE = """<table><tr><th>Year</th><th>Date</th><th>Deposit facility</th><th>MRO</th><th>MLF</th></tr>
<tr><td>2025</td><td>11 Jun.</td><td>2.00</td><td>2.15</td><td>2.40</td></tr>
<tr><td></td><td>23 Apr.</td><td>2.25</td><td>2.40</td><td>2.65</td></tr>
<tr><td>2024</td><td>18 Dec.</td><td>3.00</td><td>3.15</td><td>3.40</td></tr></table>"""

BOE = """<table><tr><th>Date Changed</th><th>Rate</th></tr><tr><td>18 Dec 25</td><td>3.75</td></tr>
<tr><td>07 Aug 25</td><td>4.00</td></tr></table>"""

BOC = """<table><tr><td>October 29, 2025</td><td>2.25</td><td>-0.25</td></tr><tr><td>July 30, 2025</td><td>2.75</td><td></td></tr></table>"""


def test_tableaux():
    assert ep.taux_fed(FED) == [(date(2024, 12, 19), 4.5), (date(2025, 9, 18), 4.25), (date(2025, 12, 11), 3.75)]
    assert ep.taux_bce(BCE) == [(date(2024, 12, 18), 3.0), (date(2025, 4, 23), 2.25), (date(2025, 6, 11), 2.0)]
    assert ep.taux_boe(BOE) == [(date(2025, 8, 7), 4.0), (date(2025, 12, 18), 3.75)]
    assert ep.taux_boc(BOC) == [(date(2025, 7, 30), 2.75), (date(2025, 10, 29), 2.25)]


def test_verite():
    t = ep.taux_fed(FED)
    assert ep.verite(date(2025, 9, 17), t) == (4.5, 4.25)        # en vigueur le lendemain
    assert ep.verite(date(2025, 7, 30), t) == (4.5, 4.5)         # statu quo
    tb = ep.taux_bce(BCE)
    assert ep.verite(date(2025, 4, 17), tb) == (3.0, 2.25)       # en vigueur six jours après
    assert ep.decision(-0.25) == "baisse" and ep.decision(0) == "maintien" and ep.decision(0.25) == "hausse"


def test_orphelines():
    t = ep.taux_fed(FED)
    assert ep.orphelines([date(2025, 9, 17)], t) == [date(2025, 12, 11)]


def test_liens():
    assert ep.dates_fed('<a href="/newsevents/pressreleases/monetary20251210a.htm">x</a>') == [date(2025, 12, 10)]
    h = '<a href="/press/pr/date/2025/html/ecb.mp250130~530b29e622.en.html">'
    assert ep.liens_bce(h) == {date(2025, 1, 30): "https://www.ecb.europa.eu/press/pr/date/2025/html/ecb.mp250130~530b29e622.en.html"}
    assert ep.date_boe("<p>Published on 06 February 2025</p>") == date(2025, 2, 6)


class FauxLecteur:
    def __init__(self, pages):
        self.pages = pages

    def lire(self, url):
        return self.pages.get(url)


def test_construire_et_tirer(tmp_path):
    pages = {ep.FED_CAL: '<a href="/newsevents/pressreleases/monetary20250917a.htm"></a>'
                         '<a href="/newsevents/pressreleases/monetary20251210a.htm"></a>'
                         '<a href="/newsevents/pressreleases/monetary20250618a.htm"></a>'
                         '<a href="/newsevents/pressreleases/monetary20250822a.htm"></a>',
             ep.FED_TAUX: FED,
             ep.FED_COM.format("20251210"): "lower the target range for the federal funds rate",
             ep.FED_COM.format("20250618"): "maintain the target range for the federal\nfunds rate",
             ep.FED_COM.format("20250822"): "Statement on Longer-Run Goals and Monetary Policy Strategy", ep.BOC_TAUX: BOC,
             ep.BOC_COM.format(a=2025, m=10, j=29): "ok", ep.BOC_COM.format(a=2025, m=7, j=30): "ok"}
    L = ep.construire(FauxLecteur(pages))
    fed = [x for x in L if x["banque"] == "fed"]
    # 2025-09-17 déjà essayé : exclu ; 2025-08-22 (cadre de politique monétaire) : pas une décision de taux
    assert [x["date"] for x in fed] == ["2025-06-18", "2025-12-10"]
    assert fed[1]["decision"] == "baisse" and fed[1]["taux_apres"] == 3.75 and fed[0]["decision"] == "maintien"
    boc = [x for x in L if x["banque"] == "boc"]
    assert [x["date"] for x in boc] == ["2025-10-29"]                  # la première ligne n'a pas de « avant »
    f = tmp_path / "p.csv"
    ep.ecrire(L, f)
    assert ep.lire_csv(f)[0]["banque"] == "boc"
    T = ep.tirer(ep.lire_csv(f))
    assert len(T) == 3 and T == ep.tirer(ep.lire_csv(f))


def test_liens_bce_et_date_boe():
    L = ep.liens_bce('<a href="ecb.mp251030~ab12.en.html">')
    assert L == {date(2025, 10, 30): "https://www.ecb.europa.eu/press/pr/date/2025/html/ecb.mp251030~ab12.en.html"}
    assert ep.date_boe("Published on 6 November 2026. At its meeting ending on 4 November 2026") == date(2026, 11, 4)
