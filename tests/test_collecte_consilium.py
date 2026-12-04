"""Calendrier du Conseil par ses flux RSS : date tirée de l'adresse de la réunion, éléments sans date écartés."""
import collecte_consilium as c


def test_lire_flux():
    x = ("<rss><channel>"
         "<item><link>https://www.consilium.europa.eu/en/meetings/european-council/2026/12/17-18/</link>"
         "<title>European Council, 17-18 December 2026</title></item>"
         "<item><link>https://www.consilium.europa.eu/en/meetings/fac/2026/12/15/</link><title></title></item>"
         "<item><link>https://www.consilium.europa.eu/en/press/</link><title>x</title></item>"
         "</channel></rss>")
    r = c.lire_flux(x, "fac")
    assert [(e["date"], e["reunion"]) for e in r] == [("2026-12-17", "European Council, 17-18 December 2026"),
                                                       ("2026-12-15", "Conseil Affaires étrangères")]
